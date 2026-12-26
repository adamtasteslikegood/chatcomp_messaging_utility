"""Session journal, snapshots, and optional transcript echo."""

import os
import secrets
from datetime import UTC, datetime
from pathlib import Path

from . import __version__, formats
from .config import Settings
from .history import Message
from .logging_setup import logger, setup_logging


def now():
    return datetime.now(UTC).isoformat()


def resume_path(root: Path, name: str) -> Path:
    if name:
        path = Path(name).expanduser()
        if not path.exists():
            path = root / name
    else:
        candidates = [p for p in root.glob("*_*") if (p / "messages.json").is_file()]
        if not candidates:
            raise ValueError("No previous session found")
        path = max(candidates, key=lambda p: (p.name[:16], p.stat().st_mtime_ns))
    if path.is_dir():
        journal = path / "history.jsonl"
        return journal if journal.exists() and journal.stat().st_size else path / "messages.json"
    return path


def append_file(path: Path, text: str):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as file:
        file.write(text)
        file.flush()
        os.fsync(file.fileno())


def new_directory(root):
    if root.resolve() == Path.home() or root.resolve().is_relative_to(Path.home() / ".chatcomp"):
        raise OSError("Choose a project-local session directory")
    for _ in range(10):
        name = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ_") + secrets.token_hex(3)
        try:
            directory = root / name
            directory.mkdir(mode=0o700, parents=True)
            return directory
        except FileExistsError:
            continue
    raise OSError("Could not allocate session")


class Session:
    def __init__(self, settings: Settings, parent=None, echo=False, echo_file=None):
        self.settings = settings
        self.echo = echo
        self.echo_file = echo_file
        try:
            self.directory = new_directory(Path(settings.session_dir).expanduser())
        except OSError:
            self.directory = None
        setup_logging(self.directory, settings.log_level, settings.redact)
        if not self.directory:
            logger.warning("Session directory unavailable. Working in memory only.")
        self.id = self.directory.name if self.directory else None
        self.meta = {
            "id": self.id,
            "version": __version__,
            "started_at": now(),
            "ended_at": None,
            "parent_session": parent,
            "turns": [],
        }
        self._index = 0
        self._dirty = False
        self.save_meta()

    def append(self, message: Message, *, partial=False):
        event = {**message, "ts": now(), "index": self._index}
        if partial:
            event["partial"] = True
        self._journal(event)
        if partial:
            return
        self._index += 1
        logger.debug("message=%d role=%s", self._index, message["role"])
        if self.echo or self.echo_file:
            text = formats.encode_markdown([self.settings.sanitize(message)])
            if self.echo:
                print(text, end="", flush=True)
            if self.echo_file:
                try:
                    append_file(Path(self.echo_file), text)
                except OSError:
                    logger.warning("Cannot write echo file", exc_info=True)

    def replace(self, messages):
        """Record edits atomically in one append, leaving prior turns recoverable."""
        self._index = len(messages)
        self._journal({"ts": now(), "replace_history": messages})
        self.snapshot(messages)

    def snapshot(self, messages):
        if self._dirty:
            self._journal({"ts": now(), "replace_history": messages})
        self._write("messages.json", messages)

    def save_meta(self):
        self.meta["config"] = self.settings.public()
        self._write("meta.json", self.meta)

    def record_turn(self, metrics):
        self.meta["turns"].append({"index": len(self.meta["turns"]), **metrics})
        self.save_meta()

    def finish(self, messages):
        self.snapshot(messages)
        self.meta["ended_at"] = now()
        self.save_meta()

    def _write(self, name, data):
        if self.directory:
            try:
                formats.atomic_write(self.directory / name, formats.encode_json(self.settings.sanitize(data)))
            except OSError:
                logger.warning("Cannot write %s", name, exc_info=True)

    def _journal(self, event):
        if self.directory:
            try:
                append_file(
                    self.directory / "history.jsonl", formats.encode_lines([self.settings.sanitize(event)])
                )
                if "replace_history" in event:
                    self._dirty = False
            except OSError:
                self._dirty = True
                logger.warning("Cannot append session history", exc_info=True)
