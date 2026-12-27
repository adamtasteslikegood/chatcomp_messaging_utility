# chatcomp handoff

## Goal and stopping point

Make repository work resumable across agents. The [shared protocol](../AGENTS.md#shared-session-memory)
and these three notes are ready for review. They describe development work.
Keep CLI conversations, credentials and runtime session files out of them.

## Project state at setup

- The setup branch starts at `4097fb2` on [M2 PR #3](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/pull/3).
  At setup, `main` was at `4113526` and lacked the contributor instructions.
  Stacking the change keeps the existing rules intact. Check the live PR base before merging.
- On this branch, [session persistence](../src/chatcomp/session.py), [transcript codecs](../src/chatcomp/formats.py)
  and [MCP tools](../src/chatcomp/tools.py) are implemented. Preserve structured content and tool call IDs.
  See [SPEC-02](../docs/specs/02-chatcomp-utility-professionalization.md) for acceptance criteria
  and [CONTRIBUTING.md](../CONTRIBUTING.md) for local checks.
- The [project checklist](../TODO.md) tracks milestones. The [short queue](TODO.md)
  flags the pending compatibility decision. No change to the public API was made here.

**Next action** Check whether PR #3 has merged before integrating the setup branch into main.
