"""Chat-completions requests: one wrapper plus streaming and non-streaming handlers.

`openai` is imported only for type checking, so importing this module stays cheap. The
caller constructs the AsyncOpenAI client.
"""

from __future__ import annotations

import asyncio
import time
import traceback
from typing import TYPE_CHECKING, Any

from .config import DEFAULT_BASE_URL, DEFAULT_MAX_RESPONSE_TIME_MS, DEFAULT_MODEL
from .errors import fail_open_wrapper
from .history import Message, MessageHistory
from .logging_setup import logger
from .manager import MessageHistoryManager

if TYPE_CHECKING:
    from openai import AsyncOpenAI

__all__ = [
    "DOT_INTERVAL_MS",
    "MessageSource",
    "await_first_response_dots",
    "create_chat_completion",
    "handle_non_streaming_response",
    "handle_streaming_response",
]

DOT_INTERVAL_MS = 100

HistoryTarget = MessageHistoryManager | MessageHistory
MessageSource = MessageHistoryManager | MessageHistory | list[Message] | Message | str


async def create_chat_completion(
    client: AsyncOpenAI,
    messages_source: MessageSource,
    *,
    endpoint: str | None = None,
    stream: bool = True,
    model: str = DEFAULT_MODEL,
    max_response_time_ms: int = DEFAULT_MAX_RESPONSE_TIME_MS,
) -> str | None:
    """Send `messages_source` to `client.chat.completions.create` and return the reply text.

    Accepts a MessageHistoryManager, MessageHistory, message list, single message dict, or
    string. Shows the '....' wait counter, fails open on timeout and errors, and dispatches
    to the streaming or non-streaming handler. A history source gets the reply appended.
    """
    try:
        messages, history_target = _resolve_messages_source(messages_source)
    except Exception as e:  # noqa: BLE001
        fail_open_wrapper(e, traceback.format_exc(), context="create_chat_completion:resolve_messages")
        return None

    client_base_url = str(getattr(client, "base_url", DEFAULT_BASE_URL)).rstrip("/")
    target_endpoint = (endpoint or client_base_url).rstrip("/")
    active_client = (
        client.with_options(base_url=target_endpoint)
        if endpoint and target_endpoint != client_base_url and hasattr(client, "with_options")
        else client
    )

    timeout_seconds = max_response_time_ms / 1000
    start_time = time.monotonic()
    first_response_event = asyncio.Event()

    print(f"Sending Request to '{target_endpoint}' (stream={stream})...")
    logger.info(
        "Sending chat completion request (endpoint=%s, model=%s, stream=%s, messages=%d)",
        target_endpoint,
        model,
        stream,
        len(messages),
    )

    dot_task = asyncio.create_task(
        await_first_response_dots(
            first_response_event=first_response_event,
            max_response_time_ms=max_response_time_ms,
        )
    )

    try:
        response = await asyncio.wait_for(
            active_client.chat.completions.create(model=model, messages=messages, stream=stream),
            timeout=timeout_seconds,
        )
    except TimeoutError as e:
        await _stop_dot_task(first_response_event, dot_task)
        print(f"\nTimeout: no response from assistant after {timeout_seconds:.1f} seconds.")
        fail_open_wrapper(e, traceback.format_exc(), context="create_chat_completion:timeout")
        return None
    except Exception as e:  # noqa: BLE001
        await _stop_dot_task(first_response_event, dot_task)
        print()
        fail_open_wrapper(e, traceback.format_exc(), context="create_chat_completion")
        return None

    if stream:
        return await handle_streaming_response(
            response,
            history_target,
            first_response_event=first_response_event,
            dot_task=dot_task,
            start_time=start_time,
            timeout_seconds=timeout_seconds,
        )
    return await handle_non_streaming_response(
        response,
        history_target,
        first_response_event=first_response_event,
        dot_task=dot_task,
        start_time=start_time,
    )


async def handle_streaming_response(
    stream: Any,
    history_target: HistoryTarget | None = None,
    *,
    first_response_event: asyncio.Event | None = None,
    dot_task: asyncio.Task[int] | None = None,
    start_time: float | None = None,
    timeout_seconds: float = DEFAULT_MAX_RESPONSE_TIME_MS / 1000,
) -> str | None:
    """Consume a streaming response: stop the wait counter on the first content chunk,
    print chunks live, then consolidate and save to `history_target`. Fails open."""
    start_ts = start_time if start_time is not None else time.monotonic()
    first_chunk_received = False
    chunks: list[str] = []

    try:
        stream_iter = stream.__aiter__()
        while True:
            try:
                if not first_chunk_received:
                    remaining = max(0.01, timeout_seconds - (time.monotonic() - start_ts))
                    chunk = await asyncio.wait_for(stream_iter.__anext__(), timeout=remaining)
                else:
                    chunk = await stream_iter.__anext__()
            except StopAsyncIteration:
                break

            if not chunk.choices:
                continue
            content = getattr(chunk.choices[0].delta, "content", None)
            if not content:
                continue

            if not first_chunk_received:
                first_chunk_received = True
                await _stop_dot_task(first_response_event, dot_task)
                elapsed_ms = int((time.monotonic() - start_ts) * 1000)
                print(f"\nResponse Received! ({elapsed_ms} ms)\n")
                logger.info("First streamed response chunk received in %d ms", elapsed_ms)
                print("## assistant\n")

            chunks.append(content)
            print(content, end="", flush=True)

    except TimeoutError as e:
        await _stop_dot_task(first_response_event, dot_task)
        print(f"\nTimeout: no response from assistant after {timeout_seconds:.1f} seconds.")
        fail_open_wrapper(e, traceback.format_exc(), context="handle_streaming_response:timeout")
        return None
    except Exception as e:  # noqa: BLE001
        await _stop_dot_task(first_response_event, dot_task)
        print()
        fail_open_wrapper(e, traceback.format_exc(), context="handle_streaming_response")
        return None
    finally:
        await _stop_dot_task(first_response_event, dot_task)

    consolidated = "".join(chunks)
    if consolidated:
        print()
        _record_assistant_response(history_target, consolidated)
        logger.info(
            "Consolidated %d chunk(s) (%d chars) and saved to message history.",
            len(chunks),
            len(consolidated),
        )
        return consolidated

    print()
    logger.warning("Stream completed with no content; nothing added to history.")
    return None


async def handle_non_streaming_response(
    response: Any,
    history_target: HistoryTarget | None = None,
    *,
    first_response_event: asyncio.Event | None = None,
    dot_task: asyncio.Task[int] | None = None,
    start_time: float | None = None,
) -> str | None:
    """Process a non-streaming response: stop the wait counter, print the assistant
    message, and save it to `history_target`. Fails open."""
    start_ts = start_time if start_time is not None else time.monotonic()

    try:
        await _stop_dot_task(first_response_event, dot_task)
        elapsed_ms = int((time.monotonic() - start_ts) * 1000)

        choices = getattr(response, "choices", None) or []
        message = choices[0].message if choices else None
        content = getattr(message, "content", None) if message is not None else None

        if content:
            print(f"\nResponse Received! ({elapsed_ms} ms)\n")
            logger.info("Non-streaming response received in %d ms (%d chars)", elapsed_ms, len(content))
            print(f"## assistant\n\n{content}\n")
            _record_assistant_response(history_target, content)
            return content

        print()
        logger.warning("Non-streaming response contained no content; nothing added to history.")
        return None
    except Exception as e:  # noqa: BLE001
        await _stop_dot_task(first_response_event, dot_task)
        print()
        fail_open_wrapper(e, traceback.format_exc(), context="handle_non_streaming_response")
        return None
    finally:
        await _stop_dot_task(first_response_event, dot_task)


async def await_first_response_dots(
    first_response_event: asyncio.Event,
    max_response_time_ms: int = DEFAULT_MAX_RESPONSE_TIME_MS,
    interval_ms: int = DOT_INTERVAL_MS,
) -> int:
    """Print '.' every `interval_ms` until the first response arrives; return ms waited."""
    time_till_response = 0
    while not first_response_event.is_set() and time_till_response < max_response_time_ms:
        print(".", end="", flush=True)
        try:
            await asyncio.wait_for(first_response_event.wait(), timeout=interval_ms / 1000)
            break
        except TimeoutError:
            time_till_response += interval_ms
    return time_till_response


async def _stop_dot_task(
    first_response_event: asyncio.Event | None,
    dot_task: asyncio.Task[int] | None,
) -> None:
    if first_response_event is not None:
        first_response_event.set()
    if dot_task is not None and not dot_task.done():
        await dot_task


def _resolve_messages_source(
    messages_source: MessageSource,
) -> tuple[list[Message], HistoryTarget | None]:
    """Normalize any MessageSource into `(messages_list, history_target)`."""
    if isinstance(messages_source, (MessageHistoryManager, MessageHistory)):
        return messages_source.get_messages(), messages_source
    if isinstance(messages_source, list):
        return messages_source, None
    if isinstance(messages_source, dict):
        return [messages_source], None
    if isinstance(messages_source, str):
        return [{"role": "user", "content": messages_source}], None
    raise TypeError(
        "messages_source must be a MessageHistoryManager, MessageHistory, "
        f"list[dict], dict, or str; got {type(messages_source).__name__}"
    )


def _record_assistant_response(history_target: HistoryTarget | None, content: str) -> None:
    """Append the assistant reply to `history_target` (if any) and log it."""
    if history_target is not None:
        history_target.add_message("assistant", content)
        logger.info("Message: %s", history_target.get_last_message())
    else:
        logger.info("Assistant response (%d chars) received without a history manager.", len(content))
