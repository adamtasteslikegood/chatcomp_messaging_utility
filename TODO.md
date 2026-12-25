# TODO

Gets the code from "cool, it's working now" to organized. Each item references the requirement it
satisfies in [SPEC-02](docs/specs/02-chatcomp-utility-professionalization.md) (`FR-n`/`NFR-n`), and
items are ordered by dependency. Later milestones are in [`ROADMAP.md`](ROADMAP.md).

File references are to commit `ca9c8a1`. `loop.py` = `openai-ccc-messaging-loop.py`, and `mh.py` =
`message_history/message_history.py`.

## M0: Stabilize (no behaviour change)

### Broken paths (would crash if reached)
- [x] `mh.py:590` `os.isdir` → `os.path.isdir`. `:586` shadows module `arg_parser`. (FR-6)
- [x] `mh.py:430` undefined `error` in `arg_parser`. (FR-7: delete this machinery instead)
- [x] `mh.py:697` `fileinput` used without import. `:708` `args.log_file` never defined by argparse.
- [x] `mh.py` `__main__` calls `load_history_from_file`, `save_history_to_file`, `write_output`, `get_status`, which exist only as `_name_`. (FR-6)
- [x] `mh.py:549-556` `_set_output_file_`: undefined `__getfilename__`, `.split` on a list, unset `self.save_path`.
- [x] `mh.py:510-511` calls `self.write_error`/`self.write_output`, which don't exist (only `_write_error_`).

### Dangerous code
- [x] Remove `eval` in `_check_parse_args` (`mh.py:378`) and the whole `ALLOWED_FUNCTIONS`/`_parse_args`/`arg_parser` block (`:365-437`). (FR-7)
- [x] `MessageHistory.__del__` clears history (`mh.py:283`). Delete it. (FR-8)
- [x] `__mul__` passes a list as `system_prompt` (`mh.py:309`). Fix or remove. (FR-8)
- [ ] **Needs your call:** `__add__` mutates `self`. Decide: return a new instance (`__add__`) and add an in-place `__iadd__`.

### Import-time side effects
- [x] Move logger handler setup into `setup_logging()`, called from `main()`. (FR-3) *Done: `loop.py` `main()` and the `message_history.py` `__main__` block each call it. Importing the package attaches no handlers.*
- [x] Remove both FastAPI `app` constructions (`mh.py:147`, `:370`) and the `/files/` router from core. Park them in a `server` module. (FR-4)
- [x] ~~Move `load_dotenv()` into `main()`~~ **Done in M1:** `cli.main()` loads `.env`, then `config.load_settings()` reads the environment. Before: `loop.py:24-27` reads the URL, model, stream and timeout from the environment at import, and the function defaults bind them, so moving the call alone would silently ignore `.env`. (FR-3, FR-21)

### Housekeeping
- [x] `requirements.txt` is four concatenated freezes. Dedupe, and drop `dotenv` in favour of `python-dotenv`. (NFR-6)
- [x] Add `.gitignore` entries: `*.swp`, `*.log`, `messages.json`, `sessions/`, `.chatcomp/`.
- [x] Delete the dead "magic methods" that only call `super()`. (FR-5)
- [x] Rename `message_history/` (package) vs the history output directory collision. Resolved by the M1 rename to `chatcomp`.

### Found during M0 (not fixed; M0 scope was the listed crashes)
- [x] *(Not ported in M1.)* `mh.py` `__main__` command REPL: `parse_user_input` returns a string, which is then called as a function, and `manager.add_message(user_input)` passes 1 arg. Replaced by M1 `repl.py`.
- [x] *(Not ported in M1.)* `mh.py` `__main__` except-branch calls `manager.write_output()` with no text, and prints its "output file must be specified" error unconditionally.
- [x] `_set_filename_` passes the extension without a dot (`"json"`), so it is always rejected as invalid. *Fixed in M1 `set_filename()`.*
- [x] Logger no longer configured on import. The handler part of AC-2 is met; `load_dotenv` at import is still deferred to M1.

## M1: Restructure

- [x] `pyproject.toml` with src layout `src/chatcomp/`, console script `chatcomp`, `__main__.py`, and an optional extra `[server]`. (FR-1, FR-4)
- [ ] Split into modules (FR-2):
  - [x] `history.py`: `MessageHistory` (pure data, no I/O, no logging)
  - [x] `manager.py`: `MessageHistoryManager`. *Persistence via `formats` lands with `formats.py` in M2.*
  - [x] `client.py`: `create_chat_completion`, plus the streaming and non-streaming handlers from `loop.py:34-294`
  - [ ] `metrics.py`: `TurnMetrics`, timers, and token counting. *Moved to M2 (no code to move yet).*
  - [x] `logging_setup.py`: shared `chatcomp` logger and `setup_logging()`. *One-line formatter and per-session handlers are M2.*
  - [x] `errors.py`: `fail_open` and `fail_open_wrapper`
  - [ ] `session.py`: session directory and files. *M2.*
  - [~] `config.py`: reads the existing env names at call time. *The flag > env > prompt > default resolver is M2.*
  - [ ] `formats.py`: json/jsonl/md codecs and the codec registry. *M2.*
  - [~] `cli.py`: `--version` only. *Full argparse is M2.*
  - [~] `repl.py`: the loop, behaviour unchanged. *Slash commands and the command registry are M2.*
- [x] Order class members by convention: constants → `__init__` → properties → public (mutate/query/persist) → dunders → private. (FR-5)
- [x] Rename `_name_` helpers to public API or `_private`. (FR-6)
- [x] `MessageHistoryManager` is currently both a subclass of and a wrapper around `MessageHistory`. Pick composition only and drop the inheritance.
- [x] Tests: `tests/` with pytest. Set up ruff (incl. `S307`), and a GitHub Actions CI on push. *NFR-5's 80% coverage target names M2 modules, so it is not claimed yet.*
- [x] Keep `openai-ccc-messaging-loop.py` as a thin shim that calls `chatcomp.cli:main`, with a deprecation note, for one release.

## M2: Professional CLI core

### Logging / output / errors
- [ ] One-line formatter. Tracebacks are collapsed in `session.log` and kept in full in `errors.log`. (FR-9, FR-11)
- [ ] Stop logging message bodies (`mh.py:336`, `:342`). Log metadata only. (FR-10)
- [ ] `--echo` / `--echo-file`: echo messages separately from logs. (FR-12)
- [ ] All diagnostics go to stderr. stdout is only for assistant output. (FR-13)
- [ ] `-L/--log-level`, `-v/-q`. (FR-14)

### Sessions
- [ ] Session directory `YYYYMMDDTHHMMSSZ_<6hex>` under `<project root>/.chatcomp/sessions` (never in home), with modes 0700/0600. (FR-15, NFR-4)
- [ ] Files: `history.jsonl` (append and flush per message), `messages.json` (atomic per turn), `meta.json`, `session.log`, `errors.log`. (FR-16, FR-17)
- [ ] Replace the exit-time filename prompt (`loop.py:298-325`) with `--save`/`/save`. (FR-18)
- [ ] `--resume [id|path]` with `parent_session`. (FR-19)
- [ ] `--load`/`/load` for .json/.jsonl/.md. (FR-20)

### Config / system prompt
- [ ] Precedence resolver: flag > env > .env (no override) > TTY prompt > default, recording the source per key. (FR-21)
- [ ] Remove the hardcoded system prompt (`loop.py:343-349`, `mh.py:180`). Sources: `-s`, `-S`, `CHATCOMP_SYSTEM_PROMPT[_FILE]`, TTY prompt, then fallback `"You are a helpful assistant."`. (FR-22)
- [ ] Remove the hardcoded opening user message (`loop.py:352-357`). (FR-23)
- [ ] `--base-url`, `--model`, `--api-key-env`. Legacy env vars still work, with a deprecation warning. (FR-24)
- [ ] `--show-config` and redacted config in `meta.json`. (FR-25, NFR-4)

### CLI
- [ ] argparse with groups, help, epilog examples, `--version`, and the alias table from FR-26. (FR-26, NFR-7)
- [ ] Scriptable mode: `-p` / stdin → stdout, `--format text|json`, exit codes 0/1/2. (FR-27)
- [ ] Slash commands mirroring flags. Command registry. readline completion and persistent input history. (FR-28, FR-35)

### Formats
- [ ] Markdown codec whose save→load round-trip is exact, including content with `## ` and fences. (FR-29)
- [ ] `register_format()` codec registry. (FR-30)

### Metrics
- [ ] Streaming: TTFT (exists, `loop.py:133`), plus stream duration (first→last token) and total ms. (FR-31)
- [ ] Non-streaming: total time-to-response (exists, `loop.py:185`), recorded in `meta.json`. (FR-32)
- [ ] Token counts: provider `usage` when present (try `stream_options.include_usage`), otherwise estimated, and labelled. (FR-33)
- [ ] Per-turn metrics to `meta.json.turns[]` and stderr, with `--no-metrics`. (FR-34)

## Up next (see ROADMAP M3+)
- [ ] `/ipython` launcher (IPython.embed with history/manager/session/client in the namespace)
- [ ] `@` mentions (port the design in `add_file_reference_output.json`)
- [ ] Cloudflare AI Search: `/chat/completions` + `/search` adapter
- [ ] Shell completions, abbreviations, user command plugins
- [ ] HTML codec · function calling/tools · FastAPI serve · MCP client/server
- [ ] SPEC-03 `/change` → worktree (M6), then the PR and relaunch loop (M7)

## Decisions needed (from spec Open Questions)
- [~] Package/import name `chatcomp`? (SPEC-02 OQ1) *Assumed `chatcomp` for M1 (the spec's proposal). Renaming later is cheap.*
- [x] Session root: project-local `.chatcomp/sessions`. Decided 2026-12-24. (SPEC-02 OQ2)
- [ ] Token estimation: `tiktoken` extra or `chars/4`? (SPEC-02 OQ3)
- [ ] `/undo` and append-only `history.jsonl`: tombstones? (SPEC-02 OQ4)
- [ ] Timestamp the folder only, or every file in it too? (SPEC-02 OQ5)
- [ ] Project root: always this checkout, or nearest `.git`/`pyproject.toml` above the working directory? Also decides where `.env` is read from. (SPEC-02 OQ6)
