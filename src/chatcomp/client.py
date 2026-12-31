"""Chat completions transport. Callers control rendering and persistence."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .config import DEFAULT_BASE_URL, DEFAULT_MAX_RESPONSE_TIME_MS, DEFAULT_MODEL
from .history import Content, Message, MessageHistory, display_text, normalize
from .logging_setup import logger
from .manager import MessageHistoryManager
from .metrics import TurnMetrics

MessageSource = MessageHistoryManager | MessageHistory | list[Message] | Message | str


def request_messages(source: MessageSource) -> list[Message]:
    if isinstance(source, (MessageHistoryManager, MessageHistory)):
        return list(source.get_messages())
    if isinstance(source, str):
        return [{"role": "user", "content": source}]
    return [normalize(m) for m in (source if isinstance(source, list) else [source])]


@dataclass
class Reply:
    metrics: TurnMetrics
    chunks: list[Content] = field(default_factory=list)
    calls: list[dict] = field(default_factory=list)
    usage: Any = None
    complete_text: bool = False

    @property
    def text(self):
        return "".join(display_text(chunk) for chunk in self.chunks)

    @property
    def content(self) -> Content:
        if all(isinstance(chunk, str) for chunk in self.chunks):
            return self.text
        parts = []
        for chunk in self.chunks:
            if isinstance(chunk, str):
                parts.append({"type": "text", "text": chunk})
            else:
                parts.extend(chunk)
        return parts

    def read_message(self, response):
        self.usage = getattr(response, "usage", None)
        if response.choices:
            choice = response.choices[0]
            message = choice.message
            if message.content:
                # Metrics also render the reply after a failed request. Keep invalid
                # content out of the buffer so reporting the failure stays safe.
                content = normalize({"role": "assistant", "content": message.content})["content"]
                self.chunks.append(content)
            self.calls = [
                call.model_dump(exclude_none=True) for call in getattr(message, "tool_calls", None) or []
            ]
            # Only the single, final text response can be used as a review decision.
            # Other clients can still display partial text and process tool calls.
            self.complete_text = (
                len(response.choices) == 1
                and getattr(choice, "finish_reason", None) == "stop"
                and getattr(message, "role", None) == "assistant"
                and isinstance(message.content, str)
                and getattr(message, "refusal", None) is None
                and getattr(message, "function_call", None) is None
                and not self.calls
            )


async def _send(client, request, url=None):
    async def send(**kwargs):
        if not url:
            return await client.chat.completions.create(**kwargs)
        from openai import AsyncStream
        from openai.types.chat import ChatCompletion, ChatCompletionChunk

        return await client.post(
            url,
            body=kwargs,
            cast_to=ChatCompletion,
            stream=kwargs["stream"],
            stream_cls=AsyncStream[ChatCompletionChunk],
        )

    if request["stream"]:
        try:
            return await send(**request, stream_options={"include_usage": True})
        except Exception as error:
            if getattr(error, "status_code", None) != 400:
                raise
            logger.debug("Retrying without stream_options")
    return await send(**request)


async def _consume(stream, reply, emit):
    try:
        async for chunk in stream:
            reply.usage = getattr(chunk, "usage", None) or reply.usage
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            if delta.content:
                reply.metrics.token()
                reply.chunks.append(delta.content)
                if emit:
                    emit(display_text(delta.content))
    finally:
        if hasattr(stream, "close"):
            await stream.close()


async def complete(
    client,
    source: MessageSource,
    *,
    endpoint=None,
    stream=True,
    model=DEFAULT_MODEL,
    max_response_time_ms=DEFAULT_MAX_RESPONSE_TIME_MS,
    emit: Callable | None = None,
    tools=None,
    on_partial=None,
    log_tracebacks: bool = False,
) -> Reply:
    """Tool rounds use non-streaming completions to receive complete function arguments."""
    messages = request_messages(source)
    base = str(getattr(client, "base_url", DEFAULT_BASE_URL)).rstrip("/")
    target = (endpoint or base).rstrip("/")
    request = {"messages": messages, "model": model, "stream": stream and not tools}
    if tools:
        request["tools"] = tools
    metrics = TurnMetrics(model, target, request["stream"])
    reply = Reply(metrics)
    logger.debug("Sending %d messages stream=%s", len(messages), metrics.stream)
    try:
        url = target if endpoint and target.endswith(("/search", "/chat/completions")) else None
        if target != base and not url:
            client = client.with_options(base_url=target)
        async with asyncio.timeout(max_response_time_ms / 1000):
            response = await _send(client, request, url)
            if metrics.stream:
                await _consume(response, reply, emit)
            else:
                reply.read_message(response)
        if not reply.text and not reply.calls:
            metrics.error = "Empty response"
            logger.warning("No assistant content received")
    except asyncio.CancelledError:
        if on_partial and reply.text:
            on_partial(reply.text)
        raise
    except Exception as error:  # noqa: BLE001 - preserve the conversation on provider failure
        metrics.error = type(error).__name__
        # Only a chat session with a private error log opts in to exception details.
        logger.error(
            "Request failed (%s) after %d ms", metrics.error, metrics._elapsed(), exc_info=log_tracebacks
        )
    try:
        metrics.finish(messages, reply.text or str(reply.calls or ""), reply.usage)
    except (TypeError, ValueError, ArithmeticError):
        logger.warning("Cannot calculate token metrics", exc_info=log_tracebacks)
    return reply


async def create_chat_completion(
    client,
    messages_source: MessageSource,
    *,
    endpoint=None,
    stream=True,
    model=DEFAULT_MODEL,
    max_response_time_ms=DEFAULT_MAX_RESPONSE_TIME_MS,
) -> str | None:
    """Convenience API. Print just the answer and append it to a live history."""

    def emit(text):
        print(text, end="", flush=True)

    reply = await complete(
        client,
        messages_source,
        endpoint=endpoint,
        stream=stream,
        model=model,
        max_response_time_ms=max_response_time_ms,
        emit=emit,
    )
    if reply.metrics.error:
        return None
    print("" if stream else reply.text)
    if isinstance(messages_source, (MessageHistory, MessageHistoryManager)):
        messages_source.add_message("assistant", reply.content)
    return reply.text
