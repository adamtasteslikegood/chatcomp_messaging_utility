"""All interface decorations go to stderr. Readline only sees editable input."""

import os
import shutil
import signal
import sys
import threading
import unicodedata
from contextlib import contextmanager
from pathlib import Path

from .logging_setup import logger
from .session import append_file


def clean(value):
    return "".join(c for c in str(value) if c.isprintable() or unicodedata.category(c) == "Co" or c in "\n\t")


class Terminal:
    def __init__(self, settings):
        tty = sys.stderr.isatty() and os.getenv("TERM") != "dumb"
        self.settings = settings
        self.color = settings.color == "always" or (
            settings.color == "auto" and tty and "NO_COLOR" not in os.environ
        )
        self.theme = settings.theme
        if self.theme == "auto":
            self.theme = "modern" if tty else "plain"
        self.tools = False
        self.nerd = self.theme == "nerd"

    def paint(self, text, style):
        return f"\033[{style}m{text}\033[0m" if self.color else text

    def note(self, text, style="38;5;110"):
        print(self.paint(clean(text), style), file=sys.stderr)

    def banner(self, session_id):
        self.note(
            "  " + ("󰭹  " if self.nerd else "") + "chatcomp  /  " + (session_id or "in memory"), "1;38;5;81"
        )
        self.note("  /help  commands    /save  export    /exit  close\n", "38;5;147")

    def label(self, role):
        icon = (
            {"you": " ", "assistant": "󰚩 ", "system": " ", "tool": " "}.get(role, "") if self.nerd else ""
        )
        return icon + role

    def prompt(self, turn):
        width = shutil.get_terminal_size().columns
        model = clean(self.settings.model).replace("\n", " ").replace("\t", " ")
        size = max(6, min(42, width - 32))
        if len(model) > size:
            model = "…" + model[1 - size :]
        label = self.label("you")
        status = "tools" if self.tools else "live" if self.settings.stream else "sync"
        if self.theme == "plain":
            return self.paint(f"{model} [{turn}] {label}> ", "1;36")
        if self.theme == "modern":
            return (
                self.paint(f"╭─ {model} ", "1;38;5;81")
                + self.paint(f"· {status} · {turn}\n", "38;5;147")
                + self.paint(f"╰─ {label} ❯ ", "1;38;5;121")
            )
        segments = [(81, model), (147, f"{status} {turn}"), (121, label)]
        if not self.color:
            return "  ".join(s for _, s in segments) + "  "
        text = ""
        for index, (bg, value) in enumerate(segments):
            after = f";48;5;{segments[index + 1][0]}" if index + 1 < len(segments) else ""
            text += self.paint(f" {value} ", f"1;38;5;17;48;5;{bg}") + self.paint("", f"38;5;{bg}" + after)
        return text + " "

    def read(self, prompt):
        print(prompt, end="", file=sys.stderr, flush=True)
        # asyncio cancels at the next await. While readline blocks, interrupt it directly.
        if threading.current_thread() is not threading.main_thread():
            return input()
        previous = signal.signal(signal.SIGINT, signal.default_int_handler)
        try:
            return input()
        finally:
            signal.signal(signal.SIGINT, previous)


@contextmanager
def editing(path: Path | None, complete, redact=str):
    try:
        import readline
    except ImportError:
        yield
        return
    previous = readline.get_completer(), readline.get_completer_delims()
    readline.set_completer_delims(" \t\n")
    readline.set_completer(lambda text, state: complete(readline.get_line_buffer(), text, state))
    libedit = getattr(readline, "backend", "") == "editline" or "libedit" in (readline.__doc__ or "")
    readline.parse_and_bind("bind ^I rl_complete" if libedit else "tab: complete")
    try:
        if path and path.is_file():
            for line in path.read_text(encoding="utf-8").splitlines()[-1000:]:
                readline.add_history(line)
    except (OSError, UnicodeError):
        logger.warning("Cannot read input history", exc_info=True)
    start = readline.get_current_history_length()
    try:
        yield
    finally:
        readline.set_completer(previous[0])
        readline.set_completer_delims(previous[1])
        end = readline.get_current_history_length()
        if path and end > start:
            try:
                lines = [readline.get_history_item(i) for i in range(start + 1, end + 1)]
                append_file(path, "".join(redact(line) + "\n" for line in lines if line))
            except OSError:
                logger.warning("Cannot save input history", exc_info=True)
