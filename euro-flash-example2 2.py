"""Example of starting an interactive session with a custom system prompt."""

import sys

from chatcomp.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["--interactive", "--system", "You are a Euro-coder", *sys.argv[1:]]))
