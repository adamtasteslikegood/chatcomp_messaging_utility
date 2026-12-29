"""Separate compact diagnostics and full tracebacks. Only install handlers at runtime."""

import logging
import sys
from pathlib import Path

logger = logging.getLogger("chatcomp")
logger.propagate = False


class Formatter(logging.Formatter):
    def __init__(self, redact, full=False):
        super().__init__("%(asctime)s %(levelname)s %(name)s %(message)s")
        self.redact = redact
        self.full = full

    def format(self, record):
        copy = logging.makeLogRecord(record.__dict__)
        if not self.full:
            copy.exc_info = copy.exc_text = None
        text = self.redact(super().format(copy))
        return text if self.full else r"\n".join(text.splitlines())


def close_logging():
    for handler in logger.handlers[:]:
        if getattr(handler, "chatcomp_owned", False):
            logger.removeHandler(handler)
            handler.close()


def setup_logging(directory: Path | None = None, level="INFO", redact=str):
    close_logging()
    logger.setLevel(logging.DEBUG)

    def attach(handler, threshold, full=False):
        handler.chatcomp_owned = True
        handler.setLevel(threshold)
        handler.setFormatter(Formatter(redact, full))
        logger.addHandler(handler)

    attach(logging.StreamHandler(sys.stderr), level)
    if directory:
        for name, threshold in (
            ("errors.log", logging.WARNING),
            ("session.log", min(logging.WARNING, logging.getLevelName(level))),
        ):
            try:
                path = directory / name
                path.touch(mode=0o600)
                attach(logging.FileHandler(path, encoding="utf-8"), threshold, name == "errors.log")
            except OSError:
                logger.warning("Cannot open %s", name, exc_info=True)
    return logger
