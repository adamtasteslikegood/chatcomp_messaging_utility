"""MessageHistoryManager: persistence, output and logging around a MessageHistory.

Composition only: the manager holds a MessageHistory and delegates to it explicitly.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from . import formats
from .history import Content, Message, MessageHistory, display_text
from .logging_setup import logger

__all__ = ["MessageHistoryManager"]


class MessageHistoryManager:
    DEFAULT_EXPORT_NAME = "messages.json"

    def __init__(self, message_history: MessageHistory | None = None):
        self.message_history = message_history if message_history is not None else MessageHistory()
        self.file_extension = ".json"
        self.filename: str | None = None
        self.save_path_full: str | None = None

    @property
    def history(self) -> list[Message]:
        return self.message_history.history

    @history.setter
    def history(self, value: list[Message]) -> None:
        self.message_history.history = value

    # --- mutate (delegated) ---------------------------------------------------

    def add_message(self, role: str, content: Content, **fields: Any) -> None:
        self.message_history.add_message(role, content, **fields)

    def set_system_message(self, content: Content) -> None:
        self.message_history.set_system_message(content)

    def remove_message_by_index(self, index: int) -> bool:
        return self.message_history.remove_message_by_index(index)

    def clear_history(self) -> MessageHistoryManager:
        self.message_history.clear_history()
        return self

    def import_history(self, history: list[Message]) -> MessageHistoryManager:
        self.message_history.history = history
        return self

    # --- query (delegated) ----------------------------------------------------

    def get_messages(self) -> list[Message]:
        return self.message_history.get_messages()

    def get_history(self) -> list[Message]:
        return self.message_history.get_history()

    def get_last_message(self) -> Message | None:
        return self.message_history.get_last_message()

    def get_message_by_index(self, index: int) -> Message | None:
        return self.message_history.get_message_by_index(index)

    def get_messages_by_role(self, role: str) -> list[Message]:
        return self.message_history.get_messages_by_role(role)

    def get_system_message(self) -> Message | None:
        return self.message_history.get_system_message()

    def get_message_count(self) -> int:
        return self.message_history.get_message_count()

    def count_messages(self) -> int:
        return self.message_history.get_message_count()

    def get_status(self) -> tuple[bool, bool, bool, bool]:
        """(initialized, history_loaded, all_messages_valid, is_ready)."""
        is_initialized = self.message_history is not None
        history_loaded = self.message_history.get_history() is not None
        all_messages_valid = all(isinstance(msg, dict) for msg in self.message_history.get_history())
        is_ready = all_messages_valid and bool(self.get_messages_by_role("user"))
        return is_initialized, history_loaded, all_messages_valid, is_ready

    # --- file settings --------------------------------------------------------

    def set_file_extension(self, file_extension: str) -> MessageHistoryManager:
        if not file_extension.startswith("."):
            raise ValueError("File extension must start with a dot")
        formats.codec(Path("output" + file_extension))
        self.file_extension = file_extension
        return self

    def get_file_extension(self) -> str:
        return self.file_extension

    def set_filename(self, filename: str) -> MessageHistoryManager:
        ext = os.path.splitext(filename)[1]
        if ext:
            self.set_file_extension(ext)
        self.filename = filename
        return self

    def get_filename(self) -> str | None:
        return self.filename

    def set_output_file(self, file_path: str) -> MessageHistoryManager:
        """Set the output path. A directory path (trailing '/') gets the filename set via
        `set_filename`, or 'message_history<ext>', joined onto it."""
        if file_path.endswith("/"):
            name = self.filename or ("message_history" + self.file_extension)
            self.save_path_full = os.path.join(file_path, name)
        else:
            ext = os.path.splitext(file_path)[1]
            if ext:
                self.set_file_extension(ext)
            self.save_path_full = file_path
        return self

    def get_output_file(self) -> str | None:
        return self.save_path_full

    # --- persist --------------------------------------------------------------

    def save_history_to_file(self, file_path: str) -> MessageHistoryManager:
        formats.save(Path(file_path), self.history)
        return self

    def save_messages_to_file(self, file_path: str = DEFAULT_EXPORT_NAME) -> MessageHistoryManager:
        return self.save_history_to_file(file_path)

    def load_history_from_file(self, file_path: str) -> MessageHistoryManager:
        return self.import_history(formats.load(Path(file_path)))

    def export_history(self, file_path: str | None = None) -> list[Message]:
        if file_path:
            path = Path(file_path)
            if str(file_path).endswith("/") or path.is_dir():
                path /= self.filename or self.DEFAULT_EXPORT_NAME
            formats.save(path, self.history)
        return self.history

    def write_error(self, text: str) -> None:
        print(text, file=sys.stderr)

    def write_output(self, text: str | Message, output_file: str | None = None) -> MessageHistoryManager:
        """Write content to the chosen destination exactly once."""
        body = text if isinstance(text, str) else display_text(text["content"])
        target = output_file or self.get_output_file()
        if target:
            formats.atomic_write(Path(target), body)
        else:
            print(body)
        return self

    def output_status(self) -> None:
        names = ["initialized", "history_loaded", "all_messages_valid", "is_ready"]
        for name, value in zip(names, self.get_status(), strict=True):
            print(f"{name}={'OK' if value else 'N/A'}", file=sys.stderr)

    def debug_print(self) -> tuple[list[Message], int]:
        print(f"Message count: {len(self)}", file=sys.stderr)
        return self.history, len(self)

    def log_message(self, message: Message) -> None:
        logger.info("role=%s chars=%d", message["role"], len(display_text(message["content"])))

    def log_messages(self) -> None:
        for msg in self.history:
            self.log_message(msg)

    # --- protocol -------------------------------------------------------------

    def __len__(self) -> int:
        return self.get_message_count()

    def __iter__(self) -> Iterator[Message]:
        return iter(self.message_history)

    def __getitem__(self, index: int) -> Message | None:
        return self.get_message_by_index(index)

    def __contains__(self, item: object) -> bool:
        return item in self.message_history

    def __str__(self) -> str:
        return str(self.message_history)

    def __repr__(self) -> str:
        return f"MessageHistoryManager({self.message_history!r})"
