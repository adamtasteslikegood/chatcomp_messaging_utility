# chatcomp handoff

## Current work

The M2 CLI, shared handoff and evaluation examples form [stack #7](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/stack/7)
in the order #3, #5, #6. Verify the current branch and `origin/main` before resuming.
An older checkout of #6 already has the MCP client but may predate the review fixes.

## Project state

- [Session persistence](../src/chatcomp/session.py), [transcript codecs](../src/chatcomp/formats.py)
  and [MCP tools](../src/chatcomp/tools.py) are implemented. Preserve structured content and tool call IDs.
  See [SPEC-02](../docs/specs/02-chatcomp-utility-professionalization.md) for acceptance criteria
  and [CONTRIBUTING.md](../CONTRIBUTING.md) for local checks.
- The [project checklist](../TODO.md) tracks milestones. The [short queue](TODO.md)
  flags the pending compatibility decision. No change to the public API was made here.

**Next action** Check [the project TODO](../TODO.md) for the next milestone and
confirm the open history API decision before changing addition semantics.
