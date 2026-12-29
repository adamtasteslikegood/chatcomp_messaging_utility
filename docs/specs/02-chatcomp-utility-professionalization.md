# SPEC-02: ChatComp Messaging Utility — Professionalization

**Author:** Adam Schoen (vision) · drafted with Claude
**Date:** 2026-12-23
**Status:** Draft
**Reviewers:** Adam Schoen
**Related specs:** SPEC-01 (Agent Software Factory), SPEC-03 (The App Is the IDE)
**Tracks:** [`TODO.md`](../../TODO.md) · [`ROADMAP.md`](../../ROADMAP.md) milestones M0–M3

---

## Context

This utility is a Python CLI and library for one job: managing **context**, meaning a
chat-completions `messages` array and its history. It has to work with any provider or service
that uses the OpenAI chat-completions shape. That includes services that are not classic LLM APIs,
such as Cloudflare AI Search (`<base_url>/chat/completions` and `<base_url>/search`). It is
deliberately hand-written. It doubles as a Python refresher, and owning the
`MessageHistory`/`MessageHistoryManager` classes is the point: the classes are the programmable
surface for brainstorming sessions, custom RAG, and later agent pipelines (SPEC-01, SPEC-03). The
primary audience is one power user: the author. It should be friendly the way `fish` is
(completions, abbreviations, discoverable functions), introspectable the way IPython is, and
scriptable the way a conventional GNU-style CLI is. "Scriptable" means as far as is reasonable for
a means-to-an-end tool, not award-winning parity.

The code works ("cool, it's working now"), but it isn't organized. A read of the code as of
`ca9c8a1` shows:

- **Hardcoded prompts.** A coding-specific system prompt and an opening user message are hardcoded
  in `openai-ccc-messaging-loop.py:343-357`. A second hardcoded default sits in
  `message_history/message_history.py:180`. The provider credential name `HETZNER_INFERENCE_TOKEN`
  is hardcoded at `openai-ccc-messaging-loop.py:337`, as are the default base URL and model
  (`:24-25`).
- **Import-time side effects.** The logger, including a file handler, is configured when
  `message_history.py` is imported (`:33-62`). A FastAPI `app` is built twice at import (`:147`,
  `:370`), so importing the history class pulls in FastAPI and Starlette.
- **Risky code.** `_check_parse_args` uses `eval` on a built string (`message_history.py:378`).
  `MessageHistory.__del__` clears the history list (`:283`), which can wipe a list that another
  object still shares.
- **Broken or dead paths.**
  - `export_history` calls `os.isdir`, which does not exist (`:590`), and shadows the module-level
    `arg_parser` name (`:586`).
  - `arg_parser` references an undefined `error` (`:430`).
  - The `__main__` block uses `fileinput` without importing it (`:697`) and reads `args.log_file`,
    which argparse never defines (`:708`).
  - It also calls public names that exist only in underscore form (`load_history_from_file`,
    `save_history_to_file`, `write_output`, `get_status`).
  - `_set_output_file_` calls `.split` on a list (`:555`) and an undefined `__getfilename__`
    (`:549`).
- **Logging is not one line per entry.** `fail_open` writes multi-line tracebacks into the shared
  log (`:89-91`). `log_message` writes whole message bodies into the same log (`:336`). Message
  content, diagnostics, and errors all share one global `message_history.log`. There is no
  per-session file and no separate error file.
- **Persistence.** History is saved only at exit, through an interactive prompt that defaults to
  `messages.json` in the CWD (`openai-ccc-messaging-loop.py:298-325`). Nothing is written per
  message, so a crash loses the session. `message_history/` (the package) and the intended history
  output directory collide by name.
- **Timing.** Streaming mode prints only time-to-first-token (`:134`). Non-streaming mode prints
  total elapsed time (`:192`). Total stream duration, time since first token, and token counts are
  not reported.
- **Housekeeping.**
  - `requirements.txt` is four `pip freeze` outputs concatenated, with duplicate pins and both
    `dotenv` and `python-dotenv`.
  - The entry script has a hyphenated name (`openai-ccc-messaging-loop.py`), so it cannot be
    imported or tested.
  - There are no tests, no `pyproject.toml`, and no argparse surface for the loop itself.

This spec defines what "organized and professional" means here. It covers the module layout,
logging and persistence, configuration precedence, the CLI surface, metrics, and markdown round-trip
for this codebase. Larger features (IPython launcher, CF AI Search, `@` mentions, HTML, tools/MCP,
FastAPI mode) are sequenced in `ROADMAP.md`. Only their seams are specified here.

## Functional Requirements

### Code organization

- FR-1: The project MUST be an installable package (`pyproject.toml`, src layout) named `chatcomp`, exposing a console script `chatcomp` and supporting `python -m chatcomp`.
- FR-2: Code MUST be split into modules with single responsibilities, at minimum: `history` (MessageHistory), `manager` (MessageHistoryManager / persistence), `client` (chat-completions request + streaming/non-streaming handlers), `metrics`, `logging_setup`, `session` (session dirs/files), `config` (precedence resolution), `cli` (argparse), `repl` (interactive loop + slash commands), `formats` (json/jsonl/markdown codecs), and `errors` (fail-open helpers).
- FR-3: Importing any `chatcomp` module MUST NOT configure logging handlers, create files or directories, construct a FastAPI app, or read `.env`. All such effects MUST happen in explicit `setup_*()` / `main()` calls.
- FR-4: FastAPI and Starlette MUST NOT be imported by the core library. Server code MUST live in an optional `chatcomp.server` module behind an `[server]` extra.
- FR-5: Within each class, members MUST be ordered: class constants → `__init__` → properties → public methods (grouped: mutate, query, persist) → dunder/protocol methods → private helpers. Dunder methods that only call `super()` (e.g. `__getattribute__`, `__dir__`, `__format__`, `__instancecheck__`, `__init_subclass__`, `__delattr__`) MUST be removed.
- FR-6: Every public method referenced anywhere in the codebase MUST exist under that exact name. The underscore-wrapped `_name_` helpers MUST be either renamed to public API or made private (`_name`).
- FR-7: The code MUST NOT call `eval`/`exec` on constructed strings. The `arg_parser`/`_parse_args`/`ALLOWED_FUNCTIONS` machinery in `message_history.py` MUST be removed or replaced by `inspect.signature().bind()`.
- FR-8: `MessageHistory.__del__` MUST NOT mutate the history. `__mul__` MUST NOT construct `MessageHistory` with a list as `system_prompt`.

### Logging, output, and errors

- FR-9: Diagnostic logging MUST emit exactly one line per log record. Tracebacks MUST be collapsed to a single line, using an escaped `\n` or a `exc=Type:msg at file:line` summary, in the session log. Full multi-line tracebacks MUST go to the session error file.
- FR-10: Message content MUST NOT be written to the diagnostic log. The log MAY record message metadata (index, role, char count, token count).
- FR-11: Each session MUST write an append-only diagnostic log file (`session.log`) and an append-only error file (`errors.log`). Records at WARNING and above MUST go to both, and full tracebacks only to `errors.log`.
- FR-12: The user MUST be able to optionally echo messages, as they are added, to stdout (`--echo`), to a dedicated file (`--echo-file PATH`), or to both. Echo output MUST be separate from diagnostic logging.
- FR-13: Diagnostic log output to the terminal MUST go to stderr, never stdout, so that stdout stays clean for piping.
- FR-14: The log level MUST be configurable via `--log-level` / `-L` and `CHATCOMP_LOG_LEVEL`, and `-v`/`-q` MUST step the level up and down.

### Sessions and persistence

- FR-15: Each run MUST create a session directory named `<UTC timestamp>_<short id>`. The timestamp MUST be ISO-8601 basic format, which sorts correctly and is filename-safe, for example `20261223T142005Z_a1b2c3`. The directory lives under a configurable root (default `<project root>/.chatcomp/sessions`, where how the project root is found is open, see Open Question 6; override `--session-dir` / `CHATCOMP_SESSION_DIR`). Every file the app generates (logs, history, exports, temp files) MUST live under the project root. The app MUST NOT write to the user's home directory or XDG directories. *(Decided 2026-12-24, OQ2.)*
- FR-16: The session directory MUST contain `session.log`, `errors.log`, `history.jsonl`, `messages.json`, and `meta.json`.
- FR-17: Every message added to the history (system, user, assistant, tool) MUST be appended to `history.jsonl` and flushed immediately (fsync on close). `messages.json` MUST be rewritten atomically (temp file + `os.replace`) after each turn.
- FR-18: On exit, the app MUST NOT require an interactive filename prompt. `--save PATH` / `/save PATH` MUST export a copy. With no explicit path, the session files are the save.
- FR-19: The user MUST be able to resume a prior session with `--resume [SESSION_ID|PATH]`, which defaults to the most recent session. Resuming MUST continue appending to a new session directory whose `meta.json` records `parent_session`.
- FR-20: `/load PATH` and `--load PATH` / `-l PATH` MUST load context from `.json` (array of messages), `.jsonl` (one message per line), or `.md` (the markdown format in FR-29).

### Configuration and system prompt

- FR-21: Every configurable value MUST resolve with this precedence: command-line flag > environment variable > `.env` file (which MUST NOT override already-exported environment variables) > interactive prompt (only when stdin is a TTY and the value is required) > built-in default.
- FR-22: No system prompt text MUST be hardcoded except the final fallback, `"You are a helpful assistant."`. Sources in precedence order are: `--system TEXT` / `-s`, `--system-file PATH` / `-S`, `CHATCOMP_SYSTEM_PROMPT`, `CHATCOMP_SYSTEM_PROMPT_FILE`, then an interactive prompt (TTY only, empty input accepts the fallback), then the fallback.
- FR-23: The app MUST NOT send an opening user message. The first user turn MUST come from `--prompt`/`-p`, stdin, or the interactive loop.
- FR-24: The provider MUST be configurable without code changes. That means `--base-url`/`-u` (`CHATCOMP_BASE_URL`), `--model`/`-m` (`CHATCOMP_MODEL`), and `--api-key-env NAME` (default `CHATCOMP_API_KEY`), which names the environment variable that holds the key. The legacy `HETZNER_INFERENCE_TOKEN`, `CHAT_COMPLETIONS_URL`, `MODEL`, `STREAM`, and `MAX_RESPONSE_TIME` MUST still be honored, with a deprecation warning.
- FR-25: The resolved config, with secrets redacted, MUST be written to `meta.json` and printed with `--show-config`.

### CLI surface

- FR-26: The CLI MUST be built with `argparse`. Every option MUST have help text, and the parser MUST provide grouped help sections (Provider, Prompt & Context, Session & Output, Logging, Metrics), an epilog of examples, `--version`, and short aliases for common options. The minimum set:

  | Long | Short | Env |
  |---|---|---|
  | `--model` | `-m` | `CHATCOMP_MODEL` |
  | `--base-url` | `-u` | `CHATCOMP_BASE_URL` |
  | `--system` / `--system-file` | `-s` / `-S` | `CHATCOMP_SYSTEM_PROMPT[_FILE]` |
  | `--prompt` | `-p` | — |
  | `--load` | `-l` | — |
  | `--resume` | `-r` | — |
  | `--stream` / `--no-stream` | — | `CHATCOMP_STREAM` |
  | `--timeout` | `-t` | `CHATCOMP_TIMEOUT_MS` |
  | `--session-dir` | `-D` | `CHATCOMP_SESSION_DIR` |
  | `--save` | `-o` | — |
  | `--echo` / `--echo-file` | `-e` / `-E` | — |
  | `--format` | `-f` | — |
  | `--log-level` | `-L` | `CHATCOMP_LOG_LEVEL` |
  | `--verbose` / `--quiet` | `-v` / `-q` | — |
  | `--metrics` / `--no-metrics` | — | `CHATCOMP_METRICS` |
  | `--show-config` | — | — |

- FR-27: The CLI MUST run non-interactively when given `--prompt` or piped stdin. It sends one turn, writes only the assistant text (or JSON with `--format json`) to stdout, and exits with code 0 on success, 1 on request or API error, and 2 on usage error.
- FR-28: The interactive REPL MUST support slash commands that mirror the CLI flags (`/model`, `/system`, `/load`, `/save`, `/history`, `/undo`, `/clear`, `/metrics`, `/config`, `/help`, `/exit`). It SHOULD provide tab completion for slash commands and file paths via `readline`, and persistent input history.

### Formats

- FR-29: `/save x.md` MUST write a markdown transcript that `/load x.md` reads back to the identical `messages` list: same roles, same content byte-for-byte, same order. Each message is a `## <role>` heading followed by its content. Content that itself contains `## ` headings or fences MUST be preserved by a fenced or delimited encoding. A front-matter block MAY carry session meta.
- FR-30: The format codec layer MUST be pluggable (`register_format(ext, encoder, decoder)`), so that later HTML output (ROADMAP M4) adds a codec without touching the manager.

### Metrics

- FR-31: In streaming mode the app MUST report three times: time-to-first-token (ms), time from first token to last token (ms), and total request time (ms). It MAY report a live "elapsed since request" counter while waiting.
- FR-32: In non-streaming mode the app MUST report total time-to-response (ms).
- FR-33: For each turn the app MUST report prompt, completion, and total token counts. When the provider returns `usage` it MUST use those values and label them `provider`. Otherwise it MUST estimate them locally and label them `estimated`. In streaming mode it SHOULD request `stream_options={"include_usage": true}` and fall back if the provider rejects it. *(Verify: provider support for `include_usage` varies.)*
- FR-34: Metrics MUST be appended per turn to `meta.json` under `turns[]` and printed to stderr. `--no-metrics` suppresses printing only.

### Extension seams (implemented in later milestones)

- FR-35: The REPL MUST expose a command registry (`register_command(name, handler, help, completer)`) so that `/ipython`, `@`-mention expansion, and tool commands can be added as plugins.
- FR-36: The client layer MUST accept an endpoint override per request, as `create_chat_completion(endpoint=...)` does today. It MUST keep request building separate from transport, so that a CF AI Search `/search` adapter can reuse history and metrics.

## Non-Functional Requirements

- NFR-1 (Reliability): A crash or SIGKILL at any point MUST lose at most the in-flight assistant response. Every completed message MUST already be on disk in `history.jsonl`.
- NFR-2 (Fail-open): Errors in logging, echo, metrics, or persistence MUST NOT end the chat loop. They MUST be recorded in `errors.log` and surfaced as a single stderr line.
- NFR-3 (Startup): `chatcomp --help` MUST complete in under 300 ms on the author's machine, which means no eager import of `openai`, FastAPI, or `tiktoken`.
- NFR-4 (Security): API keys MUST NOT appear in logs, `meta.json`, echo output, or `--show-config` output. Use the fixed marker `[redacted]` without any key suffix. Session directories MUST be created with mode `0700` and files with `0600`.
- NFR-5 (Quality): `ruff check` and `ruff format --check` MUST pass. `pytest` coverage of `history`, `manager`, `formats`, `config`, and `session` MUST be at least 80%. CI MUST run on every push.
- NFR-6 (Compatibility): The code MUST support Python 3.12+ (the venv is currently 3.15). Runtime dependencies MUST be pinned in `pyproject.toml`, and `requirements.txt` MUST be regenerated from it, deduplicated.
- NFR-7 (Usability): Every flag MUST appear in `--help`, and every slash command in `/help`, each with a one-line description and at least one example in the epilog.

## Acceptance Criteria

### AC-1: Package installs and runs (FR-1, FR-2)
Given a fresh venv
When the user runs `pip install -e .` followed by `chatcomp --version` and `python -m chatcomp --version`
Then both print the same version and exit 0

### AC-2: Import has no side effects (FR-3, FR-4)
Given an empty temp directory as CWD
When a test runs `import chatcomp, chatcomp.history, chatcomp.manager`
Then no files or directories are created, `logging.getLogger("chatcomp").handlers` is empty, and `"fastapi" not in sys.modules`

### AC-3: No eval and no destructive `__del__` (FR-7, FR-8)
Given the source tree
When `ruff` with rule `S307` runs and a test deletes a `MessageHistory` whose list is shared with another object
Then there are no `eval` findings and the shared list is unchanged

### AC-4: Public API names resolve (FR-5, FR-6)
Given the codebase
When a test asserts that every `manager.<name>(` call site resolves via `hasattr(MessageHistoryManager, name)`
Then all names resolve and no `_name_`-style methods remain

### AC-5: One line per log record (FR-9, FR-10, FR-11)
Given a session in which the API raises an exception with a traceback
When the session ends
Then every line in `session.log` parses as one record (timestamp, level, logger, message), `errors.log` contains the full traceback, and no message content appears in `session.log`

### AC-6: Echo is separate from logs (FR-12, FR-13)
Given `chatcomp -p "hi" --echo-file echo.md -q`
When the turn completes
Then `echo.md` contains the user and assistant messages, stdout contains only the assistant text, and stderr contains no INFO lines

### AC-7: Session directory layout (FR-15, FR-16)
Given `CHATCOMP_SESSION_DIR=/tmp/s`
When two sessions run back to back
Then `/tmp/s` contains two directories matching `^\d{8}T\d{6}Z_[0-9a-f]{6}$` that sort in creation order, each with all five files, at modes `0700`/`0600`

### AC-8: Per-message durability (FR-17, NFR-1)
Given an interactive session with 3 completed turns
When the process is sent SIGKILL during the 4th response
Then `history.jsonl` contains the system message plus 3 user and 3 assistant messages, and the 4th user message

### AC-9: Resume (FR-19, FR-20)
Given a prior session `S1`
When the user runs `chatcomp --resume`
Then the history from `S1` is loaded, a new session directory is created, and its `meta.json.parent_session == "S1"`

### AC-10: System prompt precedence (FR-21, FR-22)
Given `CHATCOMP_SYSTEM_PROMPT="env"` is exported and `.env` sets it to `"dotenv"`
When the user runs `chatcomp -s "flag" -p hi`, then `chatcomp -p hi`, then `env -u CHATCOMP_SYSTEM_PROMPT chatcomp -p hi </dev/null` with no `.env`
Then the system messages are `"flag"`, `"env"`, and `"You are a helpful assistant."` respectively, and no TTY prompt occurs in the third case

### AC-11: No hardcoded opening message (FR-23)
Given the user runs `chatcomp` interactively with no `--prompt`
When the REPL starts
Then the history contains exactly one system message and no request has been sent

### AC-12: Provider-agnostic config (FR-24, FR-25)
Given only the legacy variables `HETZNER_INFERENCE_TOKEN` and `CHAT_COMPLETIONS_URL` are set
When `chatcomp --show-config` runs
Then it shows the resolved base URL and a redacted key, and prints one deprecation warning per legacy variable to stderr

### AC-13: Help and aliases (FR-26, NFR-7)
Given the CLI
When the user runs `chatcomp --help`
Then all five option groups and every flag in the FR-26 table appear, and `chatcomp -m X --show-config` equals `chatcomp --model X --show-config`

### AC-14: Scriptable mode (FR-27)
Given `echo "2+2?" | chatcomp --format json`
When the request succeeds
Then stdout is one JSON object with `content`, `usage`, and `metrics` keys, and the exit code is 0. With an invalid key the exit code is 1, and with `--bogus` it is 2

### AC-15: Slash commands (FR-28, FR-35)
Given the REPL
When the user types `/he<TAB>` and then `/model foo`
Then completion yields `/help`, and the next request uses model `foo`

### AC-16: Markdown round-trip (FR-29, FR-30)
Given a history whose message content includes `## ` headings, triple-backtick fences, and unicode
When the history is saved with `/save t.md` and loaded with `/load t.md`
Then the loaded `messages` list `==` the original

### AC-17: Streaming metrics (FR-31, FR-33, FR-34)
Given a streaming request
When it completes
Then stderr shows TTFT, stream duration, total ms, and token counts labelled `provider` or `estimated`, and `meta.json.turns[-1]` contains the same values

### AC-18: Non-streaming metrics (FR-32, FR-33)
Given `--no-stream`
When the request completes
Then the total time-to-response and token counts are reported and recorded

### AC-19: Secrets redacted (NFR-4)
Given `CHATCOMP_API_KEY=sk-test-123456789`
When a session runs with `-L DEBUG`
Then `grep -r "sk-test-123456789"` over the session directory returns nothing

### AC-20: Endpoint seam (FR-36)
Given a request with `endpoint="https://x/search"`
When it is sent
Then the transport receives that URL and history and metrics are recorded as for `/chat/completions`

### AC-21: Log level controls and exit save (FR-14, FR-18)
Given the user runs `chatcomp -vv -p hi --save out.json`
When the turn completes
Then DEBUG records appear on stderr, `out.json` contains the full history, and no filename prompt was shown

## Edge Cases

- EC-1: The session root is unwritable. Fall back to an in-memory session with a stderr warning. Do not fall back to the home directory. The chat MUST continue (NFR-2).
- EC-2: Two sessions start in the same second. The `<short id>` suffix keeps directory names unique, and creation MUST use `exist_ok=False` with a retry.
- EC-3: The provider stream ends with zero content chunks. Record no assistant message, log a WARNING, and do not crash. This matches the current behavior at `openai-ccc-messaging-loop.py:165-167`.
- EC-4: The provider rejects `stream_options.include_usage` with a 400. Retry once without it and estimate tokens.
- EC-5: The timeout expires before the first token. Report the elapsed ms and record no assistant message. The user message stays in history, and `/retry` resends it.
- EC-6: A markdown file to load was not written by chatcomp, for example a hand-written file with no role headings. Treat the whole file as a single `user` message and warn.
- EC-7: A `.jsonl` line is malformed. Skip that line, report its line number in `errors.log`, and load the rest.
- EC-8: The system prompt file is missing or empty. Report a usage error (exit 2) in scripted mode. In a TTY, report a warning and fall through to the next precedence source.
- EC-9: stdin is not a TTY and a required value (the API key) is missing. Exit 2 with a message naming the env var. Never block on `input()`.
- EC-10: Ctrl-C during streaming. Stop the stream, keep the partial assistant text marked `"partial": true` in `history.jsonl` only (not in `messages.json`), and return to the prompt. A second Ctrl-C exits.
- EC-11: The disk fills while appending. Fail open per NFR-2. History stays in memory and `/save` to another path still works.
- EC-12: Legacy and new env vars are both set. The new `CHATCOMP_*` value wins, with a single warning.

## API Contracts

Library API (Python, written in TypeScript-style notation for the validator; the real types are Python dataclasses or Protocols):

```typescript
type Role = "system" | "user" | "assistant" | "tool";

interface Message {
  role: Role;
  content: string;
  name?: string;
  tool_call_id?: string;
}

interface MessageHistory {
  add(role: Role, content: string): Message;
  messages(): Message[];               // returns a copy
  by_role(role: Role): Message[];
  system: string | null;               // property, setter replaces in place at index 0
  last(): Message | null;
  pop(index?: number): Message;
  clear(keep_system?: boolean): void;
  __len__(): number;
}

interface Session {
  id: string;                          // "20261223T142005Z_a1b2c3"
  dir: string;
  append(message: Message): void;      // history.jsonl + flush
  snapshot(messages: Message[]): void; // atomic messages.json
  record_turn(t: TurnMetrics): void;   // meta.json turns[]
}

interface Codec {
  ext: string;                         // ".json" | ".jsonl" | ".md" | ".html"(M4)
  encode(messages: Message[], meta?: SessionMeta): string;
  decode(text: string): Message[];
}

interface ChatClient {
  complete(messages: Message[], opts: RequestOptions): Promise<TurnResult>;
}

interface RequestOptions {
  model: string;
  stream: boolean;
  timeout_ms: number;
  endpoint?: string;                   // per-request override (FR-36)
}

interface TurnResult {
  content: string | null;
  metrics: TurnMetrics;
  error?: { type: string; message: string };
}
```

CLI contract (scripted mode, FR-27) — stdout with `--format json`:

```typescript
interface ScriptedOutput {
  content: string;
  usage: { prompt_tokens: number; completion_tokens: number; total_tokens: number; source: "provider" | "estimated" };
  metrics: { ttft_ms?: number; stream_ms?: number; total_ms: number };
  session_id: string;
}
// Exit codes: 0 ok · 1 request/API error · 2 usage/config error
```

HTTP surface: none in this spec. `chatcomp.server` (FastAPI mode, `POST /v1/chat/completions` proxy plus `GET /sessions`) is deferred to ROADMAP M5 (see OS-4).

## Data Models

**Session directory** `<root>/<id>/`

| File | Format | Write mode | Contents |
|---|---|---|---|
| `history.jsonl` | JSON Lines | append + flush per message | `{"ts","index","role","content","partial"?}` |
| `messages.json` | JSON array | atomic replace per turn | `Message[]` ready to resend |
| `meta.json` | JSON object | atomic replace per turn | `SessionMeta` |
| `session.log` | text, 1 line/record | append | `ts level logger msg` |
| `errors.log` | text | append | WARNING+ with full tracebacks |

**SessionMeta**

| Field | Type | Constraints |
|---|---|---|
| `id` | string | matches `^\d{8}T\d{6}Z_[0-9a-f]{6}$` |
| `started_at` / `ended_at` | ISO-8601 string | UTC |
| `parent_session` | string \| null | set on `--resume` |
| `config` | object | resolved config, secrets redacted, includes `source` per key (flag/env/dotenv/prompt/default) |
| `turns` | TurnMetrics[] | one per assistant reply |
| `version` | string | chatcomp version |

**TurnMetrics**

| Field | Type | Constraints |
|---|---|---|
| `index` | int | ≥ 0 |
| `model`, `endpoint` | string | non-empty |
| `stream` | bool | |
| `ttft_ms` | int \| null | streaming only |
| `stream_ms` | int \| null | first→last token, streaming only |
| `total_ms` | int | ≥ 0 |
| `prompt_tokens`, `completion_tokens`, `total_tokens` | int | ≥ 0 |
| `usage_source` | `"provider"` \| `"estimated"` | |
| `error` | string \| null | |

## Out of Scope

- OS-1: IPython launcher (`/ipython`). Deferred to ROADMAP M3. This spec only provides the command registry seam (FR-35).
- OS-2: Cloudflare AI Search `/search` adapter and its response mapping. Deferred to M3. Only the endpoint seam is specified (FR-36).
- OS-3: `@`-mention file attachment. A design draft exists in `add_file_reference_output.json`, and 7 saved conversations elsewhere hold code for it. It is deferred to M3 as a REPL plugin.
- OS-4: FastAPI backend mode, and the MCP client/server. Deferred to M5. The existing stub routes in `message_history.py` are removed from core now (FR-4).
- OS-5: Function calling and tool use. Deferred to M4. The `Message.tool_call_id` field is reserved but unused.
- OS-6: HTML output. Deferred to M4, as a `Codec` registration (FR-30).
- OS-7: Multiple simultaneous providers or model routing. One provider per session is enough for a means-to-an-end tool.
- OS-8: A TUI framework (Textual, prompt_toolkit full-screen). Plain `readline` meets the fish-level friendliness goal at a fraction of the cost.
- OS-9: Database persistence. Files are the source of truth for this spec, and SPEC-01's Durable Object board is a separate system.

## Open Questions

1. Package name: `chatcomp` (proposed) or keep `message_history` as the import name for continuity? *M1 proceeded with `chatcomp`; not yet confirmed.*
2. ~~Session root default~~ **Decided 2026-12-24:** project-local `<project root>/.chatcomp/sessions` (git-ignored). Nothing is written outside the project root.
3. Token estimation: add `tiktoken` as an optional extra, or use a zero-dependency `chars/4` heuristic labelled `estimated`?
4. Should `/undo` remove the last user+assistant pair from `history.jsonl` too, or only append a tombstone record, keeping the log strictly append-only?
5. File naming: only the session folder is timestamped (proposed). Its files keep fixed names (`session.log`, `messages.json`, …). Should each file also carry the timestamp (e.g. `20261223T142005Z_session.log`) so copies stay self-identifying outside their folder?
6. How is the project root found? (a) Always this chatcomp checkout, located from an editable install or a `CHATCOMP_HOME`-style setting, wherever the app is run from. (b) The nearest ancestor of the working directory containing `.git` or `pyproject.toml`, so each project gets its own `.chatcomp/`. Either way the app MUST NOT fall back to the home directory. The `.env` lookup should follow the same rule; today it is found relative to the code, so a `.env` in the working directory is ignored.
