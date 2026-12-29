# chatcomp

Chat with an OpenAI-compatible provider, keep a local conversation journal and export Markdown you can load again.

## Install and check the CLI

Use Git and Python 3.12 or newer. In a POSIX shell, start from a fresh checkout.

```sh
git clone https://github.com/adamtasteslikegood/chatcomp_messaging_utility.git
cd chatcomp_messaging_utility
python -m venv .venv
. .venv/bin/activate
python -m pip install .
chatcomp --version
chatcomp --help
chatcomp --show-config
```

These checks make no inference requests and require no key. On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1`. For an editable install with test tools and MCP, see [Contributing](CONTRIBUTING.md).

## Start a conversation

Copy [env.example](env.example) to `.env` if you don't have one. Set `CHATCOMP_API_KEY`, `CHATCOMP_BASE_URL` and `CHATCOMP_MODEL` for **the same provider**. The compatibility defaults are `https://inference.hetzner.com/v1` and `zai-org/GLM-5.3-Flash`. Use the API root including the version. The SDK appends `/chat/completions` and chatcomp removes a trailing copy if present.

```sh
chatcomp --show-config
chatcomp
```

Check the resolved host before sending a message. The key appears as `[redacted]` when configured. The output can still contain your system prompt and local paths, so keep it private.

At the system prompt, type instructions or press Enter for “You are a helpful assistant.” The next prompt waits for your first message. If the key is missing, the terminal asks for it with input hidden. No opening request runs on its own.

The default prompt shows the model, streaming state and turn number. For the segmented prompt with icons, select a Nerd Font in your terminal and set `CHATCOMP_THEME=nerd`. Use `--powerline` for segments without icons or `--theme plain --no-color` for simple text. Automatic color respects `NO_COLOR` and redirected stderr.

### Use Hugging Face serverless

With the [Hugging Face CLI](https://huggingface.co/docs/huggingface_hub/guides/cli) signed in and a token allowed to call [Inference Providers](https://huggingface.co/docs/inference-providers), pass the token to this process only. The following prompt uses provider credits. To preview the configuration without a request, replace `-p 'What is JSONL?'` with `--show-config`.

```sh
HF_TOKEN="$(hf auth token)" chatcomp -n --api-key-env HF_TOKEN \
  --base-url https://router.huggingface.co/v1 \
  --model 'openai/gpt-oss-20b:cheapest' -p 'What is JSONL?'
```

If you already export `HF_TOKEN`, omit the assignment. Choose a [model with a live provider](https://huggingface.co/models?inference_provider=all). A model's Hub repository alone does not guarantee serverless availability.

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

Choose a distinct `--echo-file` when using `--load`, `--resume` or `--save`. Chatcomp rejects a shared file before sending a request. Markdown exports can use LF or CRLF framing. The loader preserves the line endings inside each message.

`/save` and `--save` atomically replace a UTF-8 file. Use `.json` for an array, `.jsonl` for one message per line, or `.md` and `.markdown` for role headings and length-adjusted fences. Embedded headings, code fences, Unicode and trailing newlines survive a round trip. Structured messages use JSON inside a fence to preserve tool IDs and parts. Ordinary Markdown loads as a single user message. A loaded system message is kept unless you supply `-s` or `-S`.

Each conversation has a private folder in `.chatcomp/sessions` with an append-only `history.jsonl`, atomic `messages.json`, `meta.json`, `session.log` and `errors.log`. Use `-D` to select another root. Readline history is stored in `.input_history` there. **Transcripts, exports and input history contain your text in plaintext.** Undo and clear append replacement records and retain earlier text in the journal. `-r` starts a new session from the latest journal, or pass a session ID or path. A cancelled stream’s partial text stays in the journal and is excluded from replay.

If an append fails but the snapshot succeeds, resume by session ID or directory to use the latest saved state. Passing a file path directly loads that file alone.

Timing includes time to first token and stream duration when streaming. Counts use provider usage when available, otherwise a labeled estimate of one token per four characters. `--no-metrics` hides reporting and keeps per-request metrics in session metadata.

`CHATCOMP_MESSAGE_FORMAT` or `--message-format` selects `auto` (preserve strings and lists), `text` (join text parts and reject other parts) or `parts` (wrap strings in text parts). Use the same switch from Python.

```python
from chatcomp import MessageHistory, MessageHistoryManager

history = MessageHistory("Be concise.", message_format="auto")
history.add_message("user", [{"type": "text", "text": "Explain this snippet."}])
history.add_message("assistant", "Please paste it here.")
MessageHistoryManager(history).save_history_to_file("notes.md")
```

## Extract code from a conversation

Use `chatcomp transcript` without a provider key. List sizes first, select an index or
language, then pass one JSON object per block to `jq` or another program.

```sh
chatcomp transcript markdown messages.json -o readable.md
chatcomp transcript blocks conversation.md --role assistant -f list
chatcomp transcript blocks conversation.md --role assistant --lang python -f first -o candidate.py
chatcomp transcript blocks conversation.md --role assistant --index 1 | jq '{lang, chars: (.code | length)}'
```

The [transcript tools guide](docs/transcript-tools.md) covers standalone answers, joining
code blocks, Python formatting and linting, opt-in model review and the local stdio server.

## MCP function calling

Install with `python -m pip install ".[mcp]"` and choose one trusted server. A stdio command launches a local process. Streamable HTTP connects to a URL. Server tool definitions go to the model and tool results become conversation context.

```sh
chatcomp --mcp-stdio 'python tools.py'
chatcomp --mcp-stdio 'chatcomp transcript serve conversation.md --role assistant'
chatcomp --mcp-http http://127.0.0.1:8000/mcp
chatcomp --mcp-http http://127.0.0.1:8000/mcp --allow-tool lookup -p 'Look up item 42'
```

Interactive calls show the function and arguments and default to declining. Repeat `--allow-tool NAME` to preapprove exact names. Scripts expose only explicitly allowed functions. Tool-enabled requests use non-streaming responses for complete arguments, with a limit of eight tool rounds per user turn. The built-in [stdio server](docs/transcript-tools.md#local-stdio-server) reads one file at launch and offers read-only tools by default.

If you interrupt a tool call, chatcomp keeps completed results and marks the active call's outcome as unknown. Queued calls are marked as not run. Check the remote operation before asking the model to try it again.

## Contribute

See [Contributing](CONTRIBUTING.md) for local checks, [the roadmap](ROADMAP.md) for milestones and [the security policy](SECURITY.md) for reporting vulnerabilities. Ask setup questions in [Discussions](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/discussions).

`python -m chatcomp` and the deprecated `openai-ccc-messaging-loop.py` shim launch the same CLI.
