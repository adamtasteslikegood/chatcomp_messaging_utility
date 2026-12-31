"""Command-line entry point. Parse help before loading any provider SDK."""

import argparse
import sys
from collections.abc import Sequence

from . import __version__
from .config import LEVELS, load_settings, project_root


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chatcomp",
        allow_abbrev=False,
        description="Chat with a completions endpoint. Run without a prompt to start a conversation.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples
  chatcomp --theme nerd --color always
  chatcomp -s "Edit for clarity" -p "Fix this sentence" -o notes.md
  chatcomp -i -S rules.md -p "Start a review" -m my-model
  cat question.txt | chatcomp -n -f json --no-stream --no-metrics
  chatcomp -r --message-format text -E transcript.md
  chatcomp -l chat.jsonl -D .chatcomp/sessions -L DEBUG -v
  chatcomp -u http://localhost:8000/v1 --api-key-env LOCAL_KEY -t 30000
  chatcomp --mcp-http http://localhost:8001/mcp --allow-tool lookup -p "Find my notes"
  chatcomp --mcp-stdio "python tools.py"
  chatcomp transcript --help    Convert histories and extract fenced code offline

Settings use flags, then environment, project .env, interactive answers and defaults.
Type /help in chat for commands. Exit codes are 0 success, 1 request or I/O failure,
2 invalid options or configuration.""",
    )
    parser.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--show-config", action="store_true", help="Print redacted settings and sources, then exit."
    )

    _provider_options(parser)
    _prompts_options(parser)
    _output_options(parser)
    _diagnostics_options(parser)
    _tools_options(parser)
    return parser


def connection_options(parser):
    provider = parser.add_argument_group("Provider")
    provider.add_argument("-m", "--model", help="Model ID (CHATCOMP_MODEL).")
    provider.add_argument("-u", "--base-url", help="API root including version (CHATCOMP_BASE_URL).")
    provider.add_argument(
        "--api-key-env", metavar="NAME", help="Credential variable (default CHATCOMP_API_KEY)."
    )
    provider.add_argument(
        "-t",
        "--timeout",
        dest="max_response_time_ms",
        metavar="MS",
        type=int,
        help="Request deadline in ms (CHATCOMP_TIMEOUT_MS, default 360000).",
    )
    return provider


def _provider_options(parser):
    provider = connection_options(parser)
    provider.add_argument(
        "--stream", action=argparse.BooleanOptionalAction, help="Stream tokens (CHATCOMP_STREAM, default on)."
    )
    provider.add_argument(
        "--message-format",
        choices=("auto", "text", "parts"),
        help="Keep mixed content, require text, or wrap text as parts (CHATCOMP_MESSAGE_FORMAT).",
    )


def _prompts_options(parser):
    context = parser.add_argument_group("Prompt & Context")
    mode = context.add_mutually_exclusive_group()
    mode.add_argument(
        "-i", "--interactive", action="store_true", help="Stay in chat after -p. Requires a terminal."
    )
    mode.add_argument(
        "-n",
        "--non-interactive",
        "--no-interactive",
        action="store_true",
        help="Never prompt. Supply -p or stdin.",
    )
    system = context.add_mutually_exclusive_group()
    system.add_argument("-s", "--system", help="System instructions (CHATCOMP_SYSTEM_PROMPT).")
    system.add_argument("-S", "--system-file", help="UTF-8 instructions (CHATCOMP_SYSTEM_PROMPT_FILE).")
    prompt = context.add_mutually_exclusive_group()
    prompt.add_argument("-p", "--prompt", help="Send this user message once. Use -i to continue.")
    prompt.add_argument("-P", "--prompt-file", help="Read the first user message from a UTF-8 file.")
    history = context.add_mutually_exclusive_group()
    history.add_argument("-l", "--load", help="Start from JSON, JSONL or Markdown history.")
    history.add_argument(
        "-r", "--resume", nargs="?", const="", metavar="ID_OR_PATH", help="Fork a session (default latest)."
    )


def _output_options(parser):
    output = parser.add_argument_group("Session & Output")
    output.add_argument(
        "-D", "--session-dir", help="Session root (CHATCOMP_SESSION_DIR, default project .chatcomp/sessions)."
    )
    output.add_argument("-o", "--save", help="Export on exit to .md, .markdown, .json or .jsonl.")
    output.add_argument(
        "-f",
        "--format",
        choices=("text", "json"),
        default="text",
        help="Answer format (JSON includes usage and timing).",
    )
    output.add_argument(
        "-e",
        "--echo",
        action="store_true",
        help="Print each added message as Markdown, including your input.",
    )
    output.add_argument("-E", "--echo-file", help="Append messages to a Markdown file as they arrive.")
    output.add_argument(
        "--theme",
        choices=("auto", "plain", "powerline", "nerd"),
        help="Prompt style (CHATCOMP_THEME). Nerd requires a Nerd Font.",
    )
    output.add_argument(
        "--color",
        choices=("auto", "always", "never"),
        help="Terminal colors (CHATCOMP_COLOR, auto respects NO_COLOR).",
    )
    output.add_argument(
        "--no-color", dest="color", action="store_const", const="never", help="Disable terminal colors."
    )
    output.add_argument(
        "--nerd-font",
        dest="theme",
        action="store_const",
        const="nerd",
        help="Use Powerline segments and Nerd Font icons.",
    )
    output.add_argument(
        "--powerline",
        dest="theme",
        action="store_const",
        const="powerline",
        help="Use Powerline segments without icons.",
    )


def _diagnostics_options(parser):
    logging = parser.add_argument_group("Logging")
    logging.add_argument(
        "-L",
        "--log-level",
        type=str.upper,
        choices=LEVELS,
        help="Diagnostic level (CHATCOMP_LOG_LEVEL, default INFO).",
    )
    logging.add_argument("-v", "--verbose", action="count", help="Increase diagnostic detail. Repeatable.")
    logging.add_argument("-q", "--quiet", action="count", help="Reduce diagnostic detail. Repeatable.")
    metrics = parser.add_argument_group("Metrics")
    metrics.add_argument(
        "--metrics",
        action=argparse.BooleanOptionalAction,
        help="Print timing and token counts to stderr (CHATCOMP_METRICS, default on).",
    )


def _tools_options(parser):
    tools = parser.add_argument_group("MCP tools (install chatcomp[mcp])")
    transport = tools.add_mutually_exclusive_group()
    transport.add_argument("--mcp-http", metavar="URL", help="Connect to a trusted Streamable HTTP server.")
    transport.add_argument(
        "--mcp-stdio", metavar="COMMAND", help="Launch a trusted local server (quoted command, no shell)."
    )
    tools.add_argument(
        "--allow-tool",
        action="append",
        metavar="NAME",
        default=[],
        help="Preapprove a tool by exact name. Repeatable. Required for scripts.",
    )


def prepare(args):
    from dotenv import dotenv_values

    tty = sys.stdin.isatty()
    if args.interactive and not tty:
        raise ValueError("-i requires a terminal")
    if args.echo and args.format == "json":
        raise ValueError("Use --echo-file with JSON output")
    prompt = args.prompt
    if args.prompt_file:
        from pathlib import Path

        prompt = Path(args.prompt_file).expanduser().read_text(encoding="utf-8")
    args.chat = (
        tty and not args.non_interactive and (args.interactive or prompt is None) and not args.show_config
    )
    settings = load_settings(
        flags=vars(args), dotenv=dotenv_values(project_root() / ".env"), interactive=args.chat
    )
    if args.show_config:
        return settings, None
    if not args.chat:
        if not settings.api_key:
            raise ValueError(f"Set {settings.api_key_env} before running a request")
        if prompt is None and not tty:
            prompt = sys.stdin.read()
        if not prompt or not prompt.strip():
            raise ValueError("Supply -p, -P or non-empty stdin")
    if args.allow_tool and not (args.mcp_http or args.mcp_stdio):
        raise ValueError("--allow-tool requires an MCP server")
    if not args.chat and (args.mcp_http or args.mcp_stdio) and not args.allow_tool:
        raise ValueError("Scripted MCP requires --allow-tool NAME")
    return settings, prompt


def main(argv: Sequence[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "transcript":
        from .transcript_cli import main as transcript_main

        return transcript_main(argv[1:])
    parser = build_parser()
    args = parser.parse_args(argv)
    import asyncio
    import json

    from .logging_setup import close_logging

    try:
        settings, prompt = prepare(args)
        if args.show_config:
            print(json.dumps(settings.public(), ensure_ascii=False, indent=2))
            return 0
        from .repl import run

        return asyncio.run(run(settings, args, prompt))
    except (ValueError, OSError) as error:
        print(f"chatcomp: {error}", file=sys.stderr)
        return 2
    except (KeyboardInterrupt, EOFError):
        print(file=sys.stderr)
        return 130
    finally:
        close_logging()
