"""Interactive commands and one-shot chat share the same turn lifecycle."""

import asyncio
import getpass
import json
import os
from pathlib import Path

from . import formats
from .client import complete
from .config import Settings, boolean
from .history import MessageHistory, display_text
from .logging_setup import logger
from .manager import MessageHistoryManager
from .session import Session, resume_path
from .terminal import Terminal, editing
from .tools import connect

COMMANDS = {}
MAX_TOOL_ROUNDS = 8


def register_command(name, handler, help, completer=None):
    """Handlers receive (chat, argument) and may return 'exit' or 'retry'."""
    COMMANDS["/" + name.lstrip("/")] = (handler, help, completer)


def _matches(prefix):
    import glob

    return glob.glob(glob.escape(prefix) + "*")


def paths(text):
    return [p + ("/" if Path(p).is_dir() else "") for p in _matches(os.path.expanduser(text))]


def completion(line, text, state):
    command = line.split(" ", 1)[0]
    if " " not in line:
        options = [key for key in COMMANDS if key.startswith(text)]
    else:
        completer = COMMANDS.get(command, (None, None, None))[2]
        options = completer(text) if completer else []
    return sorted(options)[state] if state < len(options) else None


def file_arg(arg):
    if not arg:
        raise ValueError("Supply a file path")
    if len(arg) >= 2 and arg[0] == arg[-1] and arg[0] in ("'", '"'):
        arg = arg[1:-1]
    return Path(arg).expanduser()


class Chat:
    def __init__(self, settings, session, terminal, args, manager):
        self.settings = settings
        self.session = session
        self.ui = terminal
        self.args = args
        self.manager = manager
        self.tools = None

    def add(self, role, content, **fields):
        self.manager.add_message(role, content, **fields)
        self.session.append(self.manager.get_last_message())

    def replace(self, messages):
        self.manager.import_history(messages)
        self.session.replace(self.manager.history)
        system = self.manager.get_system_message()
        self.settings.system = display_text(system["content"]) if system else ""
        self.settings.source["system"] = "history"
        self.session.save_meta()

    def help(self, _):
        for index, (name, (_, description, _)) in enumerate(COMMANDS.items()):
            self.ui.note(f"  {name:12} {description}", f"38;5;{(81, 147, 121)[index % 3]}")
        self.ui.note("  /model my-model   /save notes.md   /load notes.md   //literal slash")

    def history(self, _):
        for i, message in enumerate(self.manager.history):
            self.ui.note(f"  {i:02}  {message['role']}", "1;38;5;147")
            self.ui.note(display_text(message["content"]), "38;5;252")

    def system(self, arg):
        if arg:
            self.manager.set_system_message(arg)
            self.settings.system = arg
            self.settings.source["system"] = "prompt"
            self.session.replace(self.manager.history)
            self.session.save_meta()
        self.ui.note(self.settings.system)

    def setting(self, name, arg):
        if arg:
            value = arg if name == "model" else boolean(arg)
            setattr(self.settings, name, value)
            self.settings.source[name] = "prompt"
            self.session.save_meta()
        self.ui.note(f"{name} = {getattr(self.settings, name)}")

    def undo(self, _):
        messages = self.manager.history
        for i in reversed(range(len(messages))):
            if messages[i]["role"] == "user":
                self.replace(messages[:i])
                return
        self.ui.note("No user turn to undo")

    def save(self, arg):
        path = file_arg(arg)
        formats.save(path, self.manager.history)
        self.ui.note(f"Saved {len(self.manager)} messages to {path}", "38;5;121")

    def load(self, arg):
        self.replace(formats.load(file_arg(arg)))
        self.ui.note(f"Loaded {len(self.manager)} messages")

    def write(self, arg):
        path = file_arg(arg)
        answers = self.manager.get_messages_by_role("assistant")
        if not answers:
            raise ValueError("No assistant response to write")
        self.manager.write_output(answers[-1], str(path))
        self.ui.note(f"Wrote response to {path}", "38;5;121")

    def read_file(self, arg):
        content = file_arg(arg).read_text(encoding="utf-8")
        if not content.strip():
            raise ValueError("Empty file")
        self.add("user", content)
        return "send"

    def multiline(self, _):
        self.ui.note("Enter text. Finish with a single dot on a line.")
        lines = []
        while (line := self.ui.read(self.ui.paint("│ ", "38;5;147"))) != ".":
            lines.append(line)
        if lines:
            self.add("user", "\n".join(lines))
            return "send"

    def command(self, line):
        name, _, arg = line.partition(" ")
        if name not in COMMANDS:
            self.ui.note("Unknown command. Try /help or // to send a literal slash.", "33")
            return
        return COMMANDS[name][0](self, arg.strip())

    def confirm(self, name, arguments):
        if not self.args.chat:
            return False
        self.ui.note(f"Run {name} {json.dumps(arguments)}?", "1;33")
        return self.ui.read("Approve this call [y/N] ").strip().lower() in {"yes", "y"}

    async def send(self, client):
        if self.args.chat and self.args.format == "text":
            self.ui.note("  " + self.ui.label("assistant"), "1;38;5;81")
        for round_no in range(MAX_TOOL_ROUNDS + 1):
            reply = await self._request(client)
            if reply.metrics.error:
                return 1
            if not reply.calls:
                self.add("assistant", reply.content)
                self.session.snapshot(self.manager.history)
                self._output(reply)
                return 0
            if not self.tools or round_no == MAX_TOOL_ROUNDS:
                logger.error("Unexpected tool request or tool round limit reached")
                return 1
            self.add("assistant", reply.content, tool_calls=reply.calls)
            for index, call in enumerate(reply.calls):
                try:
                    self.ui.note(f"  {self.ui.label('tool')} · {call['function']['name']}", "38;5;215")
                    result = await self.tools.call(call, self.confirm)
                except (asyncio.CancelledError, KeyboardInterrupt):
                    # A remote operation may have completed. Close each outstanding
                    # ID without replaying an operation that could have side effects.
                    self.add("tool", "Interrupted. Outcome unknown.", tool_call_id=call["id"])
                    for queued in reply.calls[index + 1 :]:
                        self.add("tool", "Not run. Tool round cancelled.", tool_call_id=queued["id"])
                    self.session.snapshot(self.manager.history)
                    raise
                self.add("tool", result, tool_call_id=call["id"])
            self.session.snapshot(self.manager.history)
        return 1

    async def _request(self, client):
        def emit(text):
            print(text, end="", flush=True)

        def partial(text):
            self.session.append({"role": "assistant", "content": text}, partial=True)

        schemas = list(self.tools.tools.values()) if self.tools else None
        live = self.args.format == "text" and not self.args.echo and self.settings.stream and not schemas
        reply = await complete(
            client,
            self.manager,
            model=self.settings.model,
            stream=self.settings.stream,
            max_response_time_ms=self.settings.max_response_time_ms,
            log_tracebacks=self.session.directory is not None,
            emit=emit if live else None,
            tools=schemas,
            on_partial=partial,
        )
        if live and reply.text:
            print(flush=True)
        self.session.record_turn(reply.metrics.data())
        if self.settings.metrics and (reply.calls or reply.metrics.error):
            self.ui.note(reply.metrics.summary())
        return reply

    def _output(self, reply):
        if self.args.format == "json":
            print(json.dumps(reply.metrics.output(reply.text, self.session.id), ensure_ascii=False))
        elif not reply.metrics.stream and not self.args.echo:
            print(reply.text, flush=True)
        if self.settings.metrics:
            self.ui.note(reply.metrics.summary(), "38;5;110")

    def next_action(self):
        turn = 1 + len(self.manager.get_messages_by_role("user"))
        line = self.ui.read(self.ui.prompt(turn))
        if not line.strip():
            return None
        if line.lower() in ("exit", "quit"):
            return "exit"
        if line.startswith("/") and not line.startswith("//"):
            action = self.command(line)
            if action == "retry" and (self.manager.get_last_message() or {}).get("role") != "user":
                self.ui.note("Retry requires an unanswered user message")
                return None
            return action
        self.add("user", line[1:] if line.startswith("//") else line)
        return "send"

    async def loop(self, client, prompt):
        while True:
            try:
                if prompt is None:
                    action = self.next_action()
                    if action == "exit":
                        return 0
                    if action not in ("retry", "send"):
                        continue
                else:
                    self.add("user", prompt)
                    prompt = None
                await self.send(client)
            except asyncio.CancelledError:
                if asyncio.current_task().cancelling() > 1:
                    raise
                if (self.manager.get_last_message() or {}).get("role") == "tool":
                    self.ui.note("\nCancelled. Check tool outcomes before continuing.", "33")
                else:
                    self.ui.note("\nCancelled. /retry to send again or Ctrl-C to exit.", "33")
            except (EOFError, KeyboardInterrupt):
                self.ui.note("")
                return 0
            except (OSError, ValueError) as error:
                logger.warning("%s", error, exc_info=True)


register_command("help", Chat.help, "List commands and examples")
register_command("model", lambda c, a: c.setting("model", a), "[ID] Show or change model")
register_command("stream", lambda c, a: c.setting("stream", a), "[on|off] Toggle live output")
register_command("metrics", lambda c, a: c.setting("metrics", a), "[on|off] Show or hide timing and tokens")
register_command("system", Chat.system, "[TEXT] Read or replace system instructions")
register_command("history", Chat.history, "Read current context")
register_command("undo", Chat.undo, "Remove last user turn and its replies")
register_command(
    "clear", lambda c, a: c.replace(c.manager.get_messages_by_role("system")), "Keep only system messages"
)
register_command("save", Chat.save, "PATH Export .md, .json or .jsonl", paths)
register_command("load", Chat.load, "PATH Replace context from a transcript", paths)
register_command("write", Chat.write, "PATH Write only the latest answer, e.g. /write answer.md", paths)
register_command("file", Chat.read_file, "PATH Send a UTF-8 file as your next message", paths)
register_command("multi", Chat.multiline, "Compose a multiline message, end with a dot")
register_command("retry", lambda c, a: "retry", "Resend an unanswered message")
register_command(
    "config", lambda c, a: c.ui.note(formats.encode_json(c.settings.public())), "Show redacted settings"
)
register_command(
    "tools",
    lambda c, a: c.ui.note(", ".join(c.tools.tools) if c.tools else "No tools connected"),
    "List MCP functions",
)
register_command("exit", lambda c, a: "exit", "Close session and save")


def initial_context(settings, args, ui, path):
    manager = MessageHistoryManager(MessageHistory(settings.system, message_format=settings.message_format))
    if path:
        manager.load_history_from_file(str(path))
    system = manager.get_system_message()
    if path and system and settings.source["system"] != "flag":
        settings.system = display_text(system["content"])
        settings.source["system"] = "history"
    else:
        if args.chat and settings.source["system"] == "default":
            value = ui.read(ui.paint(f"  {ui.label('system')} [{settings.system}] ❯ ", "1;38;5;215"))
            if value.strip():
                settings.system = value
                settings.source["system"] = "prompt"
        manager.set_system_message(settings.system)
    return manager


async def run(settings: Settings, args, prompt) -> int:
    from openai import AsyncOpenAI

    ui = Terminal(settings)
    root = Path(settings.session_dir).expanduser()
    path = file_arg(args.load) if args.load else None
    parent = None
    if args.resume is not None:
        path = resume_path(root, args.resume)
        parent = path.parent.name
    save = file_arg(args.save) if args.save else None
    if save:
        formats.codec(save)
    if args.echo_file:
        echo = file_arg(args.echo_file)
        # Initial context is echoed too. Reject aliases before opening a session.
        for other in (path, save):
            if other and (
                echo.resolve() == other.resolve()
                or (echo.exists() and other.exists() and echo.samefile(other))
            ):
                raise ValueError("Use a separate --echo-file from the input history and --save file")
        args.echo_file = str(echo)
    if args.chat and not settings.api_key:
        settings.api_key = getpass.getpass(f"{settings.api_key_env} (hidden) ")
        if not settings.api_key:
            raise ValueError(f"Missing {settings.api_key_env}")
        settings.source["api_key"] = "prompt"
    session = Session(settings, parent, args.echo, args.echo_file)
    if args.chat:
        ui.banner(session.id)
    manager = initial_context(settings, args, ui, path)
    for message in manager.history:
        session.append(message)
    session.snapshot(manager.history)
    session.save_meta()
    chat = Chat(settings, session, ui, args, manager)
    status = 0
    try:
        async with (
            AsyncOpenAI(api_key=settings.api_key, base_url=settings.base_url) as client,
            connect(args) as tools,
        ):
            chat.tools = tools
            ui.tools = bool(tools and tools.tools)
            if args.chat:
                with editing(
                    root / ".input_history" if session.directory else None, completion, settings.redact
                ):
                    status = await chat.loop(client, prompt)
            else:
                chat.add("user", prompt)
                status = await chat.send(client)
    except Exception as error:  # noqa: BLE001 - SDKs can raise provider-specific exceptions and exception groups
        if isinstance(error, ValueError):
            logger.error("%s", error, exc_info=True)
        else:
            logger.error("Chat failed (%s). Check errors.log.", type(error).__name__, exc_info=True)
        status = 1
    finally:
        session.finish(manager.history)
        if save:
            try:
                formats.save(save, manager.history)
            except OSError:
                logger.error("Cannot save transcript", exc_info=True)
                status = 1
    return status
