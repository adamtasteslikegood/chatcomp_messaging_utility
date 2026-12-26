# chatcomp

Chat with an OpenAI-compatible provider, keep a local conversation journal and export Markdown you can load again.

## Start a conversation

Use Python 3.12 or newer. From this checkout, run

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev,mcp]"
cp -n env.example .env
```

Set `CHATCOMP_API_KEY` in your project’s `.env`. Check `CHATCOMP_BASE_URL` and `CHATCOMP_MODEL` before sending messages. Their compatibility defaults are `https://inference.hetzner.com/v1` and `zai-org/GLM-5.3-Flash`. Use `--api-key-env NAME` to read a different variable. Install with `pip install -e .` for the core CLI alone.

```sh
chatcomp --show-config
chatcomp --help
chatcomp --nerd-font
```

At the system prompt, type instructions or press Enter for “You are a helpful assistant.” The next prompt waits for your first message. If the key is missing, the terminal asks for it with input hidden. No opening request runs on its own.

The default prompt shows the model, streaming state and turn number. For the segmented prompt with icons, select a Nerd Font in your terminal and set `CHATCOMP_THEME=nerd`. Use `--powerline` for segments without icons or `--theme plain --no-color` for simple text. Automatic color respects `NO_COLOR` and redirected stderr.

## Run once or keep chatting

```sh
chatcomp -s 'Answer in one sentence' -p 'What is JSONL?'
chatcomp -S rules.md -P question.md -o conversation.md
chatcomp -i -p 'Help me draft a test plan'
cat notes.md | chatcomp -n -f json --no-stream > answer.json
chatcomp -l conversation.md -p 'List the decisions' -E additions.md
chatcomp --resume
```

A prompt, prompt file or piped stdin runs one turn. Use `-i` with a prompt to stay in the REPL. `-n` forbids prompting. stdout carries assistant text or one JSON object per answer with `content`, `usage`, `metrics` and `session_id`. `--echo` explicitly switches stdout to a transcript. `-E` appends all added messages, including starting context, to a separate Markdown file. Diagnostics and timing use stderr. Exit codes are 0 for success, 1 for request or export failure and 2 for usage or configuration errors.

Flags override exported variables, then the project `.env`, interactive answers and defaults. The nearest ancestor with a `.git` or `pyproject.toml` is the project root, falling back to the working directory. Relative file arguments use the working directory. See [env.example](env.example) for settings and `--show-config` for resolved sources. Legacy `HETZNER_INFERENCE_TOKEN`, `CHAT_COMPLETIONS_URL`, `MODEL`, `STREAM`, `MAX_RESPONSE_TIME` and `LOG_LEVEL` still work with warnings.

## Interactive commands

Tab completes commands and paths on systems with readline. Type `//` for a literal leading slash.

| Try | Effect |
|---|---|
| `/help`, `/config`, `/tools` | Inspect commands, redacted settings or connected tools |
| `/system Keep it brief`, `/model my-model` | Update instructions or model for subsequent requests |
| `/stream off`, `/metrics on` | Change streaming or timing display |
| `/multi`, `/file question.md` | Compose until a line containing only a dot, or send a UTF-8 file |
| `/history`, `/undo`, `/clear` | Read context, undo one user turn or keep only system messages |
| `/retry` | Retry the unanswered user message after an error or interrupted stream |
| `/save notes.md`, `/load notes.md` | Export or replace the entire context |
| `/write answer.md` | Write just the latest assistant text, ready to render as Markdown |
| `/exit` | Finish without a filename prompt |

## Files and message formats

`/save` and `--save` atomically replace a UTF-8 file. Use `.json` for an array, `.jsonl` for one message per line, or `.md` and `.markdown` for role headings and length-adjusted fences. Embedded headings, code fences, Unicode and trailing newlines survive a round trip. Structured messages use JSON inside a fence to preserve tool IDs and parts. Ordinary Markdown loads as a single user message. A loaded system message is kept unless you supply `-s` or `-S`.

Each conversation has a private folder in `.chatcomp/sessions` with an append-only `history.jsonl`, atomic `messages.json`, `meta.json`, `session.log` and `errors.log`. Use `-D` to select another root. Readline history is stored in `.input_history` there. **Transcripts, exports and input history contain your text in plaintext.** Undo and clear append replacement records and retain earlier text in the journal. `-r` starts a new session from the latest journal, or pass a session ID or path. A cancelled stream’s partial text stays in the journal and is excluded from replay.

Timing includes time to first token and stream duration when streaming. Counts use provider usage when available, otherwise a labeled estimate of one token per four characters. `--no-metrics` hides reporting and keeps per-request metrics in session metadata.

`CHATCOMP_MESSAGE_FORMAT` or `--message-format` selects `auto` (preserve strings and lists), `text` (join text parts and reject other parts) or `parts` (wrap strings in text parts). Use the same switch from Python.

```python
from chatcomp import MessageHistory, MessageHistoryManager

history = MessageHistory("Be concise.", message_format="auto")
history.add_message("user", [{"type": "text", "text": "Explain this snippet."}])
history.add_message("assistant", "Please paste it here.")
MessageHistoryManager(history).save_history_to_file("notes.md")
```

## MCP function calling

Install the `mcp` extra and choose one trusted server. A stdio command launches a local process. Streamable HTTP connects to a URL. Server tool definitions go to the model and tool results become conversation context.

```sh
chatcomp --mcp-stdio 'python tools.py'
chatcomp --mcp-http http://127.0.0.1:8000/mcp
chatcomp --mcp-http http://127.0.0.1:8000/mcp --allow-tool lookup -p 'Look up item 42'
```

Interactive calls show the function and arguments and default to declining. Repeat `--allow-tool NAME` to preapprove exact names. Scripts expose only explicitly allowed functions. Tool-enabled requests use non-streaming responses for complete arguments, with a limit of eight tool rounds per user turn. This is an MCP client. Hosting an MCP server remains on the [roadmap](ROADMAP.md).

## Develop

```sh
ruff check .
ruff format --check .
coverage run -m pytest
coverage report -m
```

The integration tests run against loopback fixtures. See [TODO.md](TODO.md) and [the project specs](docs/specs) for milestones. `python -m chatcomp` and the deprecated `openai-ccc-messaging-loop.py` shim launch the same CLI.
