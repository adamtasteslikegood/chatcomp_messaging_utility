# Roadmap

North star: [`docs/VISION.md`](docs/VISION.md). Three specs, all currently **Draft**:

| Spec | Scope | Lives |
|---|---|---|
| [SPEC-02 Professionalization](docs/specs/02-chatcomp-utility-professionalization.md) | Make this code organized, scriptable, durable | this repo |
| [SPEC-03 The App Is the IDE](docs/specs/03-app-is-the-ide.md) | Conversation → patch → worktree → PR → relaunch | this repo |
| [SPEC-01 Agent Software Factory](docs/specs/01-agent-software-factory.md) | Pre-open family review + Durable Object claims board | separate Workers repo; consumed here |

Rule: no milestone starts until its spec section is **Approved**. Task-level breakdown for M0–M2 is in [`TODO.md`](TODO.md).

---

## Track A: chatcomp utility

### M0: Stabilize (no behaviour change) · SPEC-02 FR-3..FR-8
Fix broken and dangerous code paths, remove import-time side effects, and clean up dependencies. This makes the code safe to refactor.

### M1: Restructure · SPEC-02 FR-1, FR-2, FR-5, FR-6
Use a `pyproject.toml` src layout with a `chatcomp` package, split it into modules, order class members by convention, and add the `chatcomp` console script. Add tests, ruff, and CI.

### M2: Professional CLI core · SPEC-02 FR-9..FR-34

Implemented, including the command and codec extension points. This pass also includes color themes, Nerd Font and Powerline prompts, multiline entry, file input and answer-only Markdown export.
- **Logging and storage:** one line per log record, separate log and error files, and per-session timestamped folders that write each message as it arrives.
- **Configuration:** values resolve as flag, then env, then prompt, then default. There is no hardcoded system prompt; the fallback is `"You are a helpful assistant."`.
- **CLI:** full argparse with aliases, scriptable `-p`/stdin mode, and slash commands with readline completion.
- **Output:** the markdown save/load round-trip, plus metrics: TTFT, stream duration, total time, and tokens.

### M3: Power-user extensions · SPEC-02 FR-35, FR-36 seams
- **`/ipython` launcher.** Drops into `IPython.embed()` with `history`, `manager`, `session`, and `client` in the namespace. Edits made there are visible when you return.
- **`@` mentions.** `@path`, `@"quoted path"`, globs, and `@@` escapes, injected as `<file path=…>` blocks. The design is already drafted in `add_file_reference_output.json`, and 7 saved conversations hold the code.
- **Cloudflare AI Search adapter.** `<base_url>/chat/completions` plus `<base_url>/search`, mapping search results into context messages.
- **fish-style friendliness.** Shell completions (`chatcomp --print-completion fish|zsh|bash`), user-defined abbreviations and aliases for slash commands, and user command plugins loaded from a config directory (the analogue of `fish_function_path`).

### M4: Richer I/O
- HTML output, registered as a codec (FR-30).
- Function calling with `tool` role messages and `tool_call_id` landed early in M2 for MCP tools.

### M5: Server and protocol modes
- FastAPI backend mode (`chatcomp serve`). An OpenAI-compatible proxy that records sessions, with session browsing.
- The MCP client supports stdio and Streamable HTTP. The [local transcript server](docs/transcript-tools.md)
  exposes one chosen snapshot over stdio. Live session operations remain planned.
- Explore a full-screen TUI only if the readline interface needs richer navigation. Keep scripted CLI operation independent.

### M6: The app is the IDE, Part I · SPEC-03 FR-1..FR-12
`/change` builds a source pack and requests a structured `ChangeSet`: markdown explanation, diffs, and metadata. The app validates the patch, applies it in a new worktree, commits it, and saves the patches and diffs to the session.

### M7: The app is the IDE, Part II · SPEC-03 FR-13..FR-17
The app tests in the worktree, runs the SPEC-01 pre-open review, opens a PR to `feat/integration`, and `/relaunch`es to pull the merged code and re-exec. The next version of the app was written during a conversation with the current one.

## Track F: agent software factory (SPEC-01; separate repo)

- **F1:** Reconcile SPEC-01's proposed contracts with the existing DO board and relay, and answer the spec's Open Questions.
- **F2:** Claims with leases and heartbeats, identity, and GitHub webhook sync.
- **F3:** Pre-open family review rounds that post findings to the board, plus a PR body template.
- **F4:** Gates. Integration does not wait for a human when the bar is met. Production, and staging on large repos, need recorded human approval. Also an MCP wrapper for harnesses.

**Dependencies:** M2 → M3 → M6. M7 needs M6 and F3. F2 has no dependency on Track A.

## Tooling (cross-cutting)
- Paper boards that mirror the three specs at outline level. They come after the markdown is reviewed.
