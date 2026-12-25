"""Deprecated entry point, kept for one release. Use `chatcomp` or `python -m chatcomp`.

Works from a source checkout even before `pip install -e .`.
"""

import sys
from pathlib import Path

try:
    from chatcomp.cli import main
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    from chatcomp.cli import main

if __name__ == "__main__":
    print(
        "Note: openai-ccc-messaging-loop.py is deprecated; run `chatcomp` instead.",
        file=sys.stderr,
    )
    raise SystemExit(main(sys.argv[1:]))
