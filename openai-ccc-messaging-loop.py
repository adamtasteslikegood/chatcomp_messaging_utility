import asyncio
import os
import sys
import time
import traceback

from openai import AsyncOpenAI

from message_history import (
    MessageHistory,
    MessageHistoryManager,
    fail_open,
    fail_open_wrapper,
    logger,
)

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception as env_err:  # noqa: BLE001
    fail_open(env_err, traceback.format_exc(), context="load_dotenv")


CHAT_COMPLETIONS_URL = os.environ.get("CHAT_COMPLETIONS_URL", "https://inference.hetzner.com/v1")
DEFAULT_MODEL = os.environ.get("MODEL", "zai-org/GLM-5.3-Flash")
MAX_RESPONSE_TIME = int(os.environ.get("MAX_RESPONSE_TIME", "360000"))  # milliseconds
DOT_INTERVAL_MS = 100  # milliseconds
SEPARATOR = "\n-_@^&=+ " + "-" * 60 + " +=&^@_-\n"


async def await_first_response_dots(
    first_response_event: asyncio.Event,
    max_response_time_ms: int = MAX_RESPONSE_TIME,
    interval_ms: int = DOT_INTERVAL_MS,
) -> int:
    """Print '.' every interval_ms while awaiting the first streamed response chunk."""
    time_till_response = 0
    while not first_response_event.is_set() and time_till_response < max_response_time_ms:
        print(".", end="", flush=True)
        try:
            await asyncio.wait_for(first_response_event.wait(), timeout=interval_ms / 1000)
            break
        except asyncio.TimeoutError:
            time_till_response += interval_ms
    return time_till_response


async def stream_response(
    client: AsyncOpenAI,
    manager: MessageHistoryManager,
    model: str = DEFAULT_MODEL,
    max_response_time_ms: int = MAX_RESPONSE_TIME,
) -> str | None:
    """Stream a chat completion, show the '....' wait counter until the first chunk,
    consolidate all chunks, and save the final assistant message via `manager`.
    Fails open on errors/timeouts so the messaging loop can continue.
    """
    timeout_seconds = max_response_time_ms / 1000
    start_time = time.monotonic()
    first_response_event = asyncio.Event()
    chunks: list[str] = []

    dot_task = asyncio.create_task(
        await_first_response_dots(
            first_response_event=first_response_event,
            max_response_time_ms=max_response_time_ms,
        )
    )

    try:
        stream = await asyncio.wait_for(
            client.chat.completions.create(
                model=model,
                messages=manager.get_messages(),
                stream=True,
            ),
            timeout=timeout_seconds,
        )

        stream_iter = stream.__aiter__()
        while True:
            try:
                if not first_response_event.is_set():
                    remaining = max(0.01, timeout_seconds - (time.monotonic() - start_time))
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

            if not first_response_event.is_set():
                first_response_event.set()
                await dot_task
                elapsed_ms = int((time.monotonic() - start_time) * 1000)
                print(f"\nResponse Received! ({elapsed_ms} ms)\n")
                logger.info("First response chunk received in %d ms", elapsed_ms)
                print("## assistant\n")

            chunks.append(content)
            print(content, end="", flush=True)

    except asyncio.TimeoutError as e:
        first_response_event.set()
        await dot_task
        print(f"\nTimeout: no response from assistant after {timeout_seconds:.1f} seconds.")
        fail_open_wrapper(e, traceback.format_exc(), context="stream_response:timeout")
        return None
    except Exception as e:  # noqa: BLE001
        first_response_event.set()
        await dot_task
        print()
        fail_open_wrapper(e, traceback.format_exc(), context="stream_response")
        return None
    finally:
        first_response_event.set()
        if not dot_task.done():
            await dot_task

    consolidated = "".join(chunks)
    if consolidated:
        print()
        manager.add_message("assistant", consolidated)
        manager.log_message(manager.get_last_message())
        logger.info(
            "Consolidated %d chunk(s) (%d chars) and saved to message history.",
            len(chunks),
            len(consolidated),
        )
        return consolidated

    print()
    manager.log_warning("Stream completed with no content; nothing added to history.")
    return None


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
    logger.info("Starting OpenAI CCC Messaging Loop (endpoint=%s, model=%s)", CHAT_COMPLETIONS_URL, DEFAULT_MODEL)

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
        print(f"Sending Request to '{CHAT_COMPLETIONS_URL}'...")

        await stream_response(client, manager)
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
                print(f"Sending Request to '{CHAT_COMPLETIONS_URL}'...")
                await stream_response(client, manager)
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
