"""MessageHistory: the chat-completions `messages` list as plain data.

No I/O and no logging here (SPEC-02 FR-2). Persistence and reporting live in `manager`.
"""

from __future__ import annotations

from typing import Any

__all__ = ["Message", "MessageHistory"]

Message = dict[str, str]


class MessageHistory:
    DEFAULT_SYSTEM_PROMPT = "You are a helpful assistant, specializing in coding."

    def __init__(self, system_prompt: str | None = None):
        prompt = system_prompt if system_prompt is not None else self.DEFAULT_SYSTEM_PROMPT
        self.history: list[Message] = [{"role": "system", "content": prompt}]

    # --- mutate ---------------------------------------------------------------

    def add_message(self, role: str, content: str) -> None:
        self.history.append({"role": role, "content": content})

    def set_system_message(self, content: str) -> None:
        """Remove every system message and put a single new one first."""
        # In place, so callers already holding this list see the change.
        self.history[:] = [msg for msg in self.history if msg["role"] != "system"]
        self.history.insert(0, {"role": "system", "content": content})

    def remove_message_by_index(self, index: int) -> bool:
        if 0 <= index < len(self.history):
            self.history.pop(index)
            return True
        return False

    def clear_history(self) -> None:
        self.history = []

    # --- query ----------------------------------------------------------------

    def get_messages(self) -> list[Message]:
        return self.history

    def get_history(self) -> list[Message]:
        return self.history

    def get_last_message(self) -> Message | None:
        return self.history[-1] if self.history else None

    def get_message_by_index(self, index: int) -> Message | None:
        return self.history[index] if 0 <= index < len(self.history) else None

    def get_messages_by_role(self, role: str) -> list[Message]:
        return [msg for msg in self.history if msg["role"] == role]

    def get_system_message(self) -> Message | None:
        system_messages = self.get_messages_by_role("system")
        return system_messages[0] if system_messages else None

    def get_message_count(self) -> int:
        return len(self.history)

    def count_messages(self) -> int:
        return self.get_message_count()

    # --- protocol -------------------------------------------------------------

    def __call__(self, *args: Any, **kwds: Any) -> list[Message]:
        """Add `(role, content)` pairs positionally or `role=content` keywords."""
        if args or kwds:
            if len(args) == 1:
                if isinstance(args[0], (list, tuple)):
                    args = args[0]
                elif isinstance(args[0], str):
                    args = [args[0]]
                else:
                    args = [str(args[0])]
            for arg in args:
                try:
                    self.add_message(*arg)
                except TypeError:
                    continue
            for key, value in kwds.items():
                try:
                    self.add_message(key, value)
                except TypeError:
                    continue
        return self.history

    def __len__(self) -> int:
        return self.get_message_count()

    def __getitem__(self, index: int) -> Message | None:
        return self.get_message_by_index(index)

    def __setitem__(self, index: int, value: Message) -> None:
        if 0 <= index < len(self.history):
            self.history[index] = value
        else:
            raise IndexError("Index out of range")

    def __delitem__(self, msg: Message) -> None:
        if msg in self.history:
            self.history.remove(msg)
        else:
            raise IndexError("Message not found")

    def __contains__(self, item: object) -> bool:
        return item in self.history

    def __iter__(self):
        return iter(self.history)

    def __popitem__(self, index: int) -> Message:
        if 0 <= index < len(self.history):
            return self.history.pop(index)
        raise IndexError("Index out of range")

    # TODO(decision): `+` currently mutates and returns the left operand. Whether it should
    # return a new instance (and `+=` mutate) is an open question; behaviour kept as-is.
    def __add__(self, other: MessageHistory | Message) -> MessageHistory:
        if isinstance(other, MessageHistory):
            self.history.extend(other.history)
        elif isinstance(other, dict):
            self.history.append(other)
        else:
            raise TypeError("Unsupported type for addition")
        return self

    def __radd__(self, other: MessageHistory | Message) -> MessageHistory:
        return self.__add__(other)

    def __mul__(self, other: int) -> MessageHistory:
        if isinstance(other, int):
            result = MessageHistory()
            result.history = self.history * other
            return result
        raise TypeError("Unsupported type for multiplication")

    def __rmul__(self, other: int) -> MessageHistory:
        return self.__mul__(other)

    def __str__(self) -> str:
        return str(self.history)

    def __repr__(self) -> str:
        return str([f"role: {m['role']}, content: {m['content']}" for m in self.history])
