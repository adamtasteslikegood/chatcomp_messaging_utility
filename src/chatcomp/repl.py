"""The interactive chat loop.

Behaviour is carried over unchanged from `openai-ccc-messaging-loop.py`, including the
opening system and user messages. SPEC-02 M2 replaces those (FR-23) and adds slash
commands and the command registry (FR-28, FR-35).
"""

from __future__ import annotations

import traceback

from .client import create_chat_completion
from .config import Settings
from .errors import fail_open_wrapper
from .history import MessageHistory
from .logging_setup import logger
from .manager import MessageHistoryManager

__all__ = ["SEPARATOR", "handle_exit", "run"]

SEPARATOR = "\n-_@^&=+ " + "-" * 60 + " +=&^@_-\n"
EXIT_WORDS = {"exit", "quit"}

_OPENING_SYSTEM_PROMPT = (
    "You are a helpful coding assistant, Specializing in Python. Currently, you are focused "
    "on OPENAI chat completion compatible CLI apps that interact with OPENAI-compatible APIs "
    "and other APIs, SDKs and CLI tools that also use the chat completions messages, and "
    "response object format for Posix/Linux shells: bash, zsh and fish. Fast API framework, "
    "and Markdown are also important. "
)
_OPENING_USER_MESSAGE = (
    "Hello. We're working on a chat completion compatible CLI app that interacts with OPENAI "
    "compatible APIs and manages the chat completions messages and message history. The next "
    "step is adding support for adding a file to the message history using the '@' symbol."
)


async def run(settings: Settings) -> None:
    """Run the chat loop until the user types exit/quit or sends EOF."""
    from openai import AsyncOpenAI  # deferred: keeps `chatcomp --version` fast (NFR-3)

    print("OpenAI CCC Messaging Loop")
    logger.info(
        "Starting OpenAI CCC Messaging Loop (endpoint=%s, model=%s, stream=%s)",
        settings.base_url,
        settings.model,
        settings.stream,
    )
    if not settings.api_key:
        # Plain text only: never pass key-related values to the logger.
        logger.warning("HETZNER_INFERENCE_TOKEN is not set; requests will likely fail.")

    manager = MessageHistoryManager(MessageHistory())
    manager.set_system_message(_OPENING_SYSTEM_PROMPT)
    print("System Message Set")
    manager.add_message("user", _OPENING_USER_MESSAGE)
    print("User Message Added")
    print("Here are the messages:")
    print(manager.get_messages())

    async with AsyncOpenAI(base_url=settings.base_url, api_key=settings.api_key) as client:
        print("OpenAI Client Initialized..")

        async def send() -> None:
            await create_chat_completion(
                client,
                manager,
                endpoint=settings.base_url,
                stream=settings.stream,
                model=settings.model,
                max_response_time_ms=settings.max_response_time_ms,
            )

        await send()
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
            if user_input.lower() in EXIT_WORDS:
                handle_exit(manager)
                break

            try:
                manager.add_message("user", user_input)
                await send()
                print(SEPARATOR)
                print(f"\nThere are {manager.count_messages()} messages so far.\n")
            except Exception as e:  # noqa: BLE001
                fail_open_wrapper(e, traceback.format_exc(), context="chat_loop")


@fail_open_wrapper(context="handle_exit")
def handle_exit(manager: MessageHistoryManager) -> None:
    """Log the history and save it, prompting for a file name (default messages.json)."""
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
