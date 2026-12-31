"""Only an explicit --review needs provider settings. No command creates a session."""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from .cli import connection_options
from .formats import write_new
from .transcript import code_blocks, parse_transcript, raw_code, render_markdown, select_blocks


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chatcomp transcript",
        description="Process a saved conversation or an answer on stdin.",
        epilog="Try chatcomp transcript blocks answer.md -f list",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    markdown = commands.add_parser(
        "markdown",
        help="Render role headings or a lossless ChatComp export.",
        epilog="Try chatcomp transcript markdown messages.json --style chatcomp -o archive.md",
    )
    markdown.add_argument(
        "--style",
        choices=("readable", "chatcomp"),
        default="readable",
        help="Show readable role headings (default) or preserve all fields in a ChatComp archive.",
    )
    blocks = commands.add_parser(
        "blocks",
        help="Emit fenced code as JSONL, a JSON array or raw code.",
        epilog="Try chatcomp transcript blocks answer.md --lang python -f first",
    )
    blocks.add_argument("--lang", help="Filter by language tag, ignoring case. Untagged fences use text.")
    blocks.add_argument("--index", type=int, help="One-based block number after role selection.")
    blocks.add_argument(
        "-f",
        "--format",
        choices=("jsonl", "json", "list", "first", "concat"),
        default="jsonl",
        help="Default jsonl. list shows indices and sizes. first writes one block. concat joins --lang.",
    )
    prepare = commands.add_parser(
        "prepare",
        allow_abbrev=False,
        help="Format and lint one Python block from JSON on stdin.",
        epilog="Try chatcomp transcript prepare < block.json",
    )
    prepare.add_argument(
        "--review",
        type=Path,
        metavar="SPEC",
        help="Send the spec file and clean code to the configured provider for one review.",
    )
    connection_options(prepare)
    serve = commands.add_parser(
        "serve",
        help="Serve one file to a local MCP client over stdio.",
        epilog="Try chatcomp transcript serve archive.md --role assistant",
    )
    serve.add_argument("source", help="UTF-8 file to snapshot once. Stdin is reserved for MCP.")
    serve.add_argument("--output-dir", type=Path, help="Allow new files in this existing directory.")
    serve.add_argument("--max-chars", type=int, default=4096, help="Characters per code or Markdown page.")
    serve.add_argument("--ruff", action="store_true", help="Offer local Python formatting and lint checks.")
    for command in (markdown, blocks, serve):
        command.add_argument(
            "--input-format",
            choices=("auto", "plain", "markdown", "json", "jsonl"),
            default="auto",
            help="Detect by extension or content (default). Use plain to read one answer literally.",
        )
        command.add_argument("--role", help="Keep only this role, e.g. assistant.")
    for command in (markdown, blocks):
        command.add_argument("source", nargs="?", default="-", help="UTF-8 file, or - for stdin (default).")
        command.add_argument("-o", "--output", type=Path, help="Create a new private file instead of stdout.")
    return parser


def read_messages(args):
    fmt = args.input_format
    if args.source == "-":
        text = sys.stdin.read()
    else:
        path = Path(args.source)
        text = path.read_bytes().decode("utf-8-sig")
        if fmt == "auto":
            fmt = {".md": "markdown", ".markdown": "markdown", ".json": "json", ".jsonl": "jsonl"}.get(
                path.suffix.lower(), "auto"
            )
    messages = parse_transcript(text, fmt)
    return [m for m in messages if args.role is None or m["role"] == args.role]


def _render_blocks(args, messages):
    blocks = select_blocks(code_blocks(messages), args.lang, args.index)
    if args.format == "list":
        return json.dumps([b.summary() for b in blocks], ensure_ascii=False) + "\n"
    if args.format in ("first", "concat"):
        if args.format == "concat" and not args.lang:
            raise ValueError("concat requires --lang")
        return raw_code(blocks, concat=args.format == "concat") + "\n"
    payloads = [block.payload() for block in blocks]
    if args.format == "json":
        return json.dumps(payloads, ensure_ascii=False) + "\n"
    return "".join(json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n" for item in payloads)


def _prepare(args):
    import asyncio

    from .preprocess import prepare_python, review

    try:
        item = json.load(sys.stdin)
    except json.JSONDecodeError as exc:
        raise ValueError("Pipe exactly one JSON block to prepare. Select it with --index.") from exc
    if not isinstance(item, dict):
        raise ValueError("Expected one JSON object with lang and code")
    candidate = prepare_python(item.get("lang"), item.get("code"))
    if args.review and candidate["status"] == "prepared":
        candidate = asyncio.run(review(candidate, args.review, vars(args)))
    print(json.dumps(candidate, ensure_ascii=False))
    return 1 if candidate["status"] == "hold" else 0


def main(argv: Sequence[str]) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "prepare":
            return _prepare(args)
        if args.command == "serve":
            from .transcript_mcp import build_server

            if args.source == "-":
                raise ValueError("Select a file. MCP uses stdin for its protocol.")
            app = build_server(read_messages(args), args.output_dir, args.max_chars, ruff=args.ruff)
            app.run(transport="stdio")
            return 0
        messages = read_messages(args)
        if args.command == "markdown":
            output = render_markdown(messages, args.style)
        else:
            output = _render_blocks(args, messages)
        if args.output:
            write_new(args.output, output)
        else:
            sys.stdout.write(output)
        return 0
    except (OSError, ValueError) as exc:
        print(f"chatcomp transcript: {exc}", file=sys.stderr)
        return 2
