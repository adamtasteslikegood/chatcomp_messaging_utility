# chatcomp handoff

## Current work

The M2 CLI, shared handoff and evaluation examples merged through
[stack #7](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/stack/7).
[PR #8](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/pull/8)
adds [offline transforms and local stdio tools](../docs/transcript-tools.md)
on top of `6e7cede`. The four supporting files have been archived locally and
removed from the proposed merge. Keep new conversations out of Git unless the
maintainer explicitly selects them for publication. Use synthetic fixtures in tests.

## Project state

- [Session persistence](../src/chatcomp/session.py), [transcript codecs](../src/chatcomp/formats.py)
  and [MCP tools](../src/chatcomp/tools.py) are implemented. Preserve structured content and tool call IDs.
  See [SPEC-02](../docs/specs/02-chatcomp-utility-professionalization.md) for acceptance criteria
  and [CONTRIBUTING.md](../CONTRIBUTING.md) for local checks.
- The [parser](../src/chatcomp/transcript.py) separates history framing from code.
  The [server](../src/chatcomp/transcript_mcp.py) serves one selected snapshot.
  Output tools require an existing destination supplied at launch.
- [Python preparation](../src/chatcomp/preprocess.py) uses isolated Ruff on stdin.
  Only explicit CLI review sends a clean candidate and spec to the model. Tests used
  loopback and the real stdio SDK. Live model performance remains unverified.
- The [short queue](TODO.md) flags the pending history addition decision.

**Next action** Check #8's current state before resuming. Merge only after passing
checks and independent review. After merge, consult the [project TODO](../TODO.md).
