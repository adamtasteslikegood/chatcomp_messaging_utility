"""MessageHistory: the chat-completions `messages` list as plain data.

No I/O and no logging here (SPEC-02 FR-2). Persistence and reporting live in `manager`.
"""

from __future__ import annotations

from typing import Any, Literal, NotRequired, TypedDict

Content = str | list[dict[str, Any]]
MessageFormat = Literal["auto", "text", "parts"]


class Message(TypedDict):
    role: str
    content: Content
    name: NotRequired[str]
    tool_call_id: NotRequired[str]
    tool_calls: NotRequired[list[dict[str, Any]]]


def normalize(message: Message, mode: MessageFormat = "auto") -> Message:
    """Validate at ingress. Never silently discard a non-text part."""
    if (
        not isinstance(message, dict)
        or not isinstance(message.get("role"), str)
        or not message["role"].strip()
        or not message["role"].isprintable()
    ):
        raise ValueError("Each message needs a role")
    content = message.get("content")
    if content is None and message.get("tool_calls"):
        content = ""
    if isinstance(content, list) and all(isinstance(part, dict) for part in content):
        if mode == "text":
            if any(p.get("type") != "text" or not isinstance(p.get("text"), str) for p in content):
                raise ValueError("Non-text content requires --message-format auto or parts")
            content = "".join(p["text"] for p in content)
    elif isinstance(content, str):
        if mode == "parts" and not message.get("tool_calls"):
            content = [{"type": "text", "text": content}]
    else:
        raise ValueError("Expected string content or a list of content objects")
    if mode not in ("auto", "text", "parts"):
        raise ValueError("Invalid message format")
    return {**message, "content": content}


def display_text(content: Content) -> str:
    if isinstance(content, str):
        return content
    return "".join(str(p.get("text", "[" + str(p.get("type", "part")) + "]")) for p in content)


class MessageHistory:
    DEFAULT_SYSTEM_PROMPT = "You are a helpful assistant."

    def __init__(self, system_prompt: Content | None = None, *, message_format: MessageFormat = "auto"):
        self.message_format = message_format
        self._history: list[Message] = []
        self.add_message("system", self.DEFAULT_SYSTEM_PROMPT if system_prompt is None else system_prompt)

    @property
    def history(self) -> list[Message]:
        return self._history

    @history.setter
    def history(self, messages: list[Message]) -> None:
        self._history = [normalize(m, self.message_format) for m in messages]

    def add_message(self, role: str, content: Content, **fields: Any) -> None:
        self.history.append(normalize({"role": role, "content": content, **fields}, self.message_format))

    def set_system_message(self, content: Content) -> None:
        system = normalize({"role": "system", "content": content}, self.message_format)
        self.history[:] = [system, *(msg for msg in self.history if msg["role"] != "system")]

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
        if (
            len(args) == 1
            and isinstance(args[0], (list, tuple))
            and (not args[0] or not isinstance(args[0][0], str))
        ):
            args = args[0]
        for pair in args:
            if isinstance(pair, dict):
                self.add_message(**pair)
            else:
                self.add_message(*pair)
        for role, content in kwds.items():
            self.add_message(role, content)
        return self.history

    def __len__(self) -> int:
        return self.get_message_count()

    def __getitem__(self, index: int) -> Message | None:
        return self.get_message_by_index(index)

    def __setitem__(self, index: int, value: Message) -> None:
        if 0 <= index < len(self.history):
            self.history[index] = normalize(value, self.message_format)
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
            self.history.extend([normalize(m, self.message_format) for m in other.history])
        elif isinstance(other, dict):
            self.history.append(normalize(other, self.message_format))
        else:
            raise TypeError("Unsupported type for addition")
        return self

    def __radd__(self, other: MessageHistory | Message) -> MessageHistory:
        return self.__add__(other)

    def __mul__(self, other: int) -> MessageHistory:
        if isinstance(other, int):
            result = MessageHistory(message_format=self.message_format)
            result.history = self.history * other
            return result
        raise TypeError("Unsupported type for multiplication")

    def __rmul__(self, other: int) -> MessageHistory:
        return self.__mul__(other)

    def __str__(self) -> str:
        return str(self.history)

    def __repr__(self) -> str:
        return str([f"role: {m['role']}, content: {m['content']}" for m in self.history])
