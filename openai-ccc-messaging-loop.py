import asyncio
import os
import sys
import time
import traceback
from typing import Any

from openai import AsyncOpenAI

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception as env_err:  # noqa: BLE001
    print(f"Warning: failed to load .env: {env_err}", file=sys.stderr)

from message_history import (
    MessageHistory,
    MessageHistoryManager,
    fail_open,
    fail_open_wrapper,
    logger,
)


CHAT_COMPLETIONS_URL = os.environ.get("CHAT_COMPLETIONS_URL", "https://inference.hetzner.com/v1")
DEFAULT_MODEL = os.environ.get("MODEL", "zai-org/GLM-5.3-Flash")
STREAM: bool = os.environ.get("STREAM", "true").strip().lower() not in {"0", "false", "no", "off"}
MAX_RESPONSE_TIME = int(os.environ.get("MAX_RESPONSE_TIME", "360000"))  # milliseconds
DOT_INTERVAL_MS = 100  # milliseconds
SEPARATOR = "\n-_@^&=+ " + "-" * 60 + " +=&^@_-\n"

MessageSource = MessageHistoryManager | MessageHistory | list[dict[str, str]] | dict[str, str] | str


async def await_first_response_dots(
    first_response_event: asyncio.Event,
    max_response_time_ms: int = MAX_RESPONSE_TIME,
    interval_ms: int = DOT_INTERVAL_MS,
) -> int:
    """Print '.' every interval_ms while awaiting the first response from the API."""
    time_till_response = 0
    while not first_response_event.is_set() and time_till_response < max_response_time_ms:
        print(".", end="", flush=True)
        try:
            await asyncio.wait_for(first_response_event.wait(), timeout=interval_ms / 1000)
            break
        except asyncio.TimeoutError:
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
) -> tuple[list[dict[str, str]], MessageHistoryManager | MessageHistory | None]:
    """Normalize a manager, MessageHistory, message list, single dict, or raw string
    into `(messages_list, history_target)`.
    """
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


def _record_assistant_response(
    history_target: MessageHistoryManager | MessageHistory | None,
    content: str,
) -> None:
    """Save and log an assistant response via the manager/MessageHistory instance if provided."""
    if history_target is not None:
        history_target.add_message("assistant", content)
        history_target.log_message(history_target.get_last_message())
    else:
        logger.info("Assistant response (%d chars) received without a history manager.", len(content))


async def handle_streaming_response(
    stream: Any,
    history_target: MessageHistoryManager | MessageHistory | None = None,
    *,
    first_response_event: asyncio.Event | None = None,
    dot_task: asyncio.Task[int] | None = None,
    start_time: float | None = None,
    timeout_seconds: float = MAX_RESPONSE_TIME / 1000,
) -> str | None:
    """Consume a streaming ChatCompletion response, stop the '....' wait counter on
    the first content chunk, stream output live, consolidate all chunks, and save
    to `history_target`. Fails open on errors/timeouts.
    """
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

            delta = chunk.choices[0].delta
            content = getattr(delta, "content", None)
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

    except asyncio.TimeoutError as e:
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
    history_target: MessageHistoryManager | MessageHistory | None = None,
    *,
    first_response_event: asyncio.Event | None = None,
    dot_task: asyncio.Task[int] | None = None,
    start_time: float | None = None,
) -> str | None:
    """Process a non-streaming ChatCompletion response, stop the '....' wait counter,
    print the assistant message, and save it to `history_target`. Fails open on errors.
    """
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


async def create_chat_completion(
    client: AsyncOpenAI,
    messages_source: MessageSource,
    *,
    endpoint: str | None = None,
    stream: bool = STREAM,
    model: str = DEFAULT_MODEL,
    max_response_time_ms: int = MAX_RESPONSE_TIME,
) -> str | None:
    """Wrapper around `client.chat.completions.create` that accepts a
    MessageHistoryManager, MessageHistory, message list, single message dict, or string,
    manages the '....' wait counter and fail-open timeout/error handling, and dispatches
    to `handle_streaming_response` or `handle_non_streaming_response` based on `stream`.
    """
    try:
        messages, history_target = _resolve_messages_source(messages_source)
    except Exception as e:  # noqa: BLE001
        fail_open_wrapper(e, traceback.format_exc(), context="create_chat_completion:resolve_messages")
        return None

    client_base_url = str(getattr(client, "base_url", CHAT_COMPLETIONS_URL)).rstrip("/")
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
            active_client.chat.completions.create(
                model=model,
                messages=messages,
                stream=stream,
            ),
            timeout=timeout_seconds,
        )
    except asyncio.TimeoutError as e:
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


@fail_open_wrapper(context="handle_exit")
def handle_exit(manager: MessageHistoryManager) -> None:
    """Log and save message history on exit with fail-open fallback to messages.json."""
    manager.log_messages()
    try:
        file_name = input("Enter a file name to save messages [messages.json]: ").strip()
    except (EOFError, KeyboardInterrupt):
        file_name = ""

    if not file_name:
        file_name = "messages.json"

    try:
        manager.save_messages_to_file(file_name)
        print(f"Messages saved to {file_name}")
    except Exception as e:  # noqa: BLE001
        fail_open_wrapper(e, traceback.format_exc(), context=f"save_messages_to_file({file_name})")
        print("Failed to save messages to specified file, falling back to messages.json...")
        try:
            manager.save_messages_to_file("messages.json")
            print("Messages saved to messages.json")
        except Exception as fallback_err:  # noqa: BLE001
            fail_open_wrapper(
                fallback_err,
                traceback.format_exc(),
                context="save_messages_to_file(messages.json)",
            )
    finally:
        print("Exiting...")


async def main() -> None:
    print("OpenAI CCC Messaging Loop")
    logger.info(
        "Starting OpenAI CCC Messaging Loop (endpoint=%s, model=%s, stream=%s)",
        CHAT_COMPLETIONS_URL,
        DEFAULT_MODEL,
        STREAM,
    )

    api_key = os.environ.get("HETZNER_INFERENCE_TOKEN")
    if not api_key:
        logger.warning("HETZNER_INFERENCE_TOKEN is not set; requests will likely fail.")

    message_history: MessageHistory = MessageHistory()
    manager: MessageHistoryManager = MessageHistoryManager(message_history)
    manager.set_system_message(
        "You are a helpful coding assistant, Specializing in Python. Currently, you are focused "
        "on OPENAI chat completion compatible CLI apps that interact with OPENAI-compatible APIs "
        "and other APIs, SDKs and CLI tools that also use the chat completions messages, and "
        "response object format for Posix/Linux shells: bash, zsh and fish. Fast API framework, "
        "and Markdown are also important. "
    )
    print("System Message Set")

    manager.add_message(
        "user",
        "Hello. We're working on a chat completion compatible CLI app that interacts with OPENAI "
        "compatible APIs and manages the chat completions messages and message history. The next "
        "step is adding support for adding a file to the message history using the '@' symbol.",
    )
    print("User Message Added")

    messages = manager.get_messages()
    print("Here are the messages:")
    print(messages)

    async with AsyncOpenAI(
        base_url=CHAT_COMPLETIONS_URL,
        api_key=api_key,
    ) as client:
        print("OpenAI Client Initialized..")

        await create_chat_completion(
            client,
            manager,
            endpoint=CHAT_COMPLETIONS_URL,
            stream=STREAM,
        )
        print(SEPARATOR)
        print(f"There are {manager.count_messages()} messages so far.")

        while True:
            try:
                user_input = input("\nType your response (or 'exit' to quit): ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                handle_exit(manager)
                break

            if not user_input:
                continue

            if user_input.lower() in {"exit", "quit"}:
                handle_exit(manager)
                break

            try:
                manager.add_message("user", user_input)
                await create_chat_completion(
                    client,
                    manager,
                    endpoint=CHAT_COMPLETIONS_URL,
                    stream=STREAM,
                )
                print(SEPARATOR)
                print(f"\nThere are {manager.count_messages()} messages so far.\n")
            except Exception as e:  # noqa: BLE001
                fail_open_wrapper(e, traceback.format_exc(), context="chat_loop")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nInterrupted. Exiting...")
        sys.exit(0)
