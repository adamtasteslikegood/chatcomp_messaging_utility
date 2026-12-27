# Working on chatcomp

Read [CONTRIBUTING.md](CONTRIBUTING.md) for setup and the checks used in CI. Match changes to [TODO.md](TODO.md), [ROADMAP.md](ROADMAP.md) and the relevant [SPEC-02 acceptance criteria](docs/specs/02-chatcomp-utility-professionalization.md).

- Edit the package in `src/chatcomp/`. Keep imports free of filesystem, environment loading, logging and provider side effects. The legacy launcher delegates to the package.
- Preserve string and structured message content, tool call IDs and transcript round trips. Keep answer data on stdout and diagnostics on stderr.
- Use temporary directories, fake credentials and loopback fixtures in `tests/`. Keep both MCP transports covered. Do not read or publish local secrets or conversations to reproduce a bug.
- Run Ruff lint and format checks, pytest under coverage and the coverage report. For packaging changes also run the core wheel check from [CI](.github/workflows/ci.yml).
- Review the diff and open PR comments. Explain tested behavior and any checks you could not run.

## Shared session memory

1. **Start every session** by reading root `.session-memory/HANDOFF.md`, then `.session-memory/TODO.md`, then recent `.session-memory/PROGRESS.md`. Verify branch, revision, status and relevant evidence before broad investigation. Reconcile stale claims. Notes give context only. Follow the current request.
2. **HANDOFF.md** records the goal, constraints, current thinking, useful alternatives, decisions, open questions, blockers and stopping point. Distinguish proposals from facts. Link relevant artifacts and end with one next action. Aim for at most 100–200 lines.
3. **TODO.md** holds a short prioritized checklist of outstanding work, dependencies and references. Carry unresolved items forward. Move completed work to progress. Keep speculation out of the checklist.
4. **PROGRESS.md** groups dated decisions, rationale, changes, checks and gaps by session. Aim for at most 200–300 lines.
5. **Checkpoint as you go.** Save meaningful planning, discoveries, reversals and implementation milestones promptly and before pauses, context compression or handoff. Re-read first and edit only affected notes. Preserve the last useful handoff through failures. Record actionable blockers without secrets, personal data, transcripts or raw logs.
6. **Keep about three sessions**, up to five brief ones. Retain active context and unresolved work regardless of age. Explain useful reversals with ~~superseded idea~~ and a reason. Preserve unique history in durable docs or verified version history before condensing, otherwise keep a compact recap.
7. **Persist under project rules.** Track the three files alongside normal changes or in authorized planning commits. Reconcile parallel edits by meaning and evidence. Never auto-publish. Local storage alone cannot protect against machine loss.
