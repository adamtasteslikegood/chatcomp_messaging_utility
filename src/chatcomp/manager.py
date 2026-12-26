"""MessageHistoryManager: persistence, output and logging around a MessageHistory.

Composition only: the manager holds a MessageHistory and delegates to it explicitly.
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Iterator

from .history import Message, MessageHistory
from .logging_setup import logger

__all__ = ["MessageHistoryManager"]


class MessageHistoryManager:
    VALID_FILE_EXTENSIONS = [
        ".json",
        ".csv",
        ".txt",
        ".markdown",
        ".md",
        ".tsv",
        ".jsonl",
        ".html",
        ".rich text",
    ]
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

    def add_message(self, role: str, content: str) -> None:
        self.message_history.add_message(role, content)

    def set_system_message(self, content: str) -> None:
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
        # Kept from the original: true only when this module itself runs as __main__.
        is_ready = all_messages_valid and __name__ == "__main__"
        return is_initialized, history_loaded, all_messages_valid, is_ready

    # --- file settings --------------------------------------------------------

    def set_file_extension(self, file_extension: str) -> MessageHistoryManager:
        if file_extension not in self.VALID_FILE_EXTENSIONS:
            valid = ", ".join(self.VALID_FILE_EXTENSIONS)
            msg = f"Invalid file extension: {file_extension}. Valid extensions are: {valid}"
            logger.error(msg)
            self.write_error(msg)
            self.write_output(msg)
            return self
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
        """Write the history as a JSON array of messages, creating parent directories."""
        parent_dir = os.path.dirname(file_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(self.message_history.get_history(), f, indent=2, ensure_ascii=False)
        logger.info("Saved %d message(s) to %s", self.count_messages(), file_path)
        return self

    def save_messages_to_file(self, file_path: str = DEFAULT_EXPORT_NAME) -> MessageHistoryManager:
        return self.save_history_to_file(file_path)

    def load_history_from_file(self, file_path: str) -> MessageHistoryManager:
        with open(file_path, encoding="utf-8") as f:
            self.message_history.history = json.load(f)
        return self

    def export_history(self, file_path: str | None = None) -> list[Message]:
        """Save the history as JSON and return it. A directory path gets `self.filename`
        (or messages.json) inside it. Other formats arrive with the codec layer (FR-30)."""
        if not file_path:
            return self.message_history.get_history()
        if not (file_path.endswith("/") or os.path.isdir(file_path)):
            self.save_history_to_file(file_path)
            return self.message_history.get_history()
        if not os.path.isdir(file_path):
            try:
                os.makedirs(file_path)
            except Exception as e:  # noqa: BLE001
                logger.error(e)
            else:
                logger.info("Directory %s created", file_path)
        self.save_history_to_file(os.path.join(file_path, self.filename or self.DEFAULT_EXPORT_NAME))
        return self.message_history.get_history()

    # --- output and logging ---------------------------------------------------

    def write_error(self, text: str) -> None:
        print(text, file=sys.stderr)

    def write_output(self, text: str, output_file: str | None = None) -> MessageHistoryManager:
        """Print `text`, and also write it to `output_file` (or the configured output file)."""
        if output_file is None:
            output_file = self.get_output_file()
        if output_file is not None:
            try:
                with open(output_file, "w", encoding="utf-8") as f:
                    f.write(text)
            except Exception as e:  # noqa: BLE001
                print(f"Error writing to file: {e}")
        print(text)
        return self

    def output_status(self) -> None:
        names = ["initialized", "history_loaded", "all_messages_valid", "is_ready"]
        for name, value in zip(names, self.get_status(), strict=True):
            color = "Green" if value else "Red"
            print(f"{name}={'OK' if value else 'N/A'} color={color}")
        print()

    def debug_print(self) -> tuple[list[Message], int]:
        print(self.history)
        print(f"Message count: {self.get_message_count()}")
        return self.history, self.get_message_count()

    def log_message(self, message: object) -> None:
        logger.info("Message: %s", message)

    def log_messages(self) -> None:
        messages = self.get_messages()
        logger.info("Logging %d message(s) in history:", len(messages))
        for idx, msg in enumerate(messages):
            logger.info("[%d] %s", idx, msg)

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
