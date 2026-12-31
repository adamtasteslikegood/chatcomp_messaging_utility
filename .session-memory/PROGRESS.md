# Progress

## 2026-12-30 — PR #8 merge preparation

- The maintainer authorized merging [#8](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/pull/8)
  after regression tests, passing CI and independent review. Archived and verified
  all four supporting files locally. Exclude them from the final tree and use a
  squash merge so earlier feature commits stay out of main's ancestry.
- Added fresh-process loopback tests for concise diagnostics and a single complete
  answer before approval. The tests reproduced the review findings on the original code.
- Bound MCP child diagnostics to the current stderr after a focused test exposed a
  closed handle on the second invocation. Both stdio cases pass together.
- Cross-review led to regression tests for private session logging, malformed review
  output and partial journal markers. Added literal input for standalone Markdown
  that resembles an archive, plus examples in CLI help. Ruff and all 127 tests
  passed locally on Python 3.12–3.15 with 91% configured coverage.

## 2026-12-30 — Review of public transcript changes

- [#6](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/pull/6)
  merged via the stack at `6e7cede`. All four inline threads have replies and are resolved.
  The 24 indexed exports remain on main. A removed working file remains in the source
  branch history. A clean final diff does not establish erasure.
- [#8](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/pull/8)
  was reviewed at `52ce837` with 16 successful checks and no comments, reviews or threads.
  Main has no active protection. No feature or test references to the four added
  root Markdown filenames were found. Assess publication separately from CI.
- Isolated copies without the four additions or existing exports passed Ruff lint and
  format, 99 tests on each Python 3.12–3.15, both MCP transports, 91% configured
  coverage and the core wheel check on 3.12. Separate synthetic loopback checks
  identified two review-path gaps. Keep the details private per [SECURITY.md](../SECURITY.md).
  No provider calls, archive uploads, PR writes or app changes.
- Saved the detailed review locally under ignored `.chatcomp/reviews/`. Verified the
  difference between ignored and tracked exports in a disposable repository and
  shared a [synthetic Git example](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/discussions/4#discussioncomment-20901124).

## 2026-12-28 — Local transcript tools

- Started `feat/transcript-tools` from merged `main` (`6e7cede`). The goal is to turn
  saved histories into Markdown, selected code or JSONL for scripts and a local stdio
  client. Decode ChatComp framing first so message envelopes never become code.
- Keep source selection with the operator, keep file output opt-in, and separate
  deterministic preprocessing from any provider call. Use invented fixtures.
- Verified the CLI and stdio server against the SDK. The server reads one snapshot,
  pages code and Markdown, and exposes new-file writes only with an output directory.
  An index selects one block because same-language examples need not form one program.
- Added a Python preparation step using isolated Ruff. Optional review sends only
  a clean candidate and its spec. Duplicate JSON keys, invalid reviews, provider
  failures and major or critical issues hold the candidate.
- Verified 99 tests on Python 3.12–3.15, 91% configured coverage and 94% across
  the four new modules. The six guide examples passed, using a local fixture for
  provider steps. No live model calls, execution of extracted code or Git push.
- Shared a [jq example](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/discussions/4#discussioncomment-20855833)
  tested on merged main using an invented conversation.

## 2026-12-28 — Stack integration

- Verified that #6 already contains the CLI from #3 and the handoff from #5.
  Linked all three in [stack #7](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/stack/7).
- Kept the active checkout separate from integration work. Resolved the M2
  ignore-file conflict by retaining both log and coverage exclusions.
- Added regression tests and fixed echo collisions, journal recovery after
  failed appends, interrupted MCP rounds and CRLF Markdown framing in #3.
  Ruff passed and 74 tests passed locally with 91% coverage of the configured modules.
- The setup dependency on #3 is now enforced by the stack order.

## 2026-12-27 — Initial shared handoff

- Found no prior tracked notes in fetched history and no local handoff directory.
  Earlier adherence to a shared protocol could not be assessed.
- Added the seven setup-session-memory v0.3.0 rules to [AGENTS.md](../AGENTS.md)
  and directed [Claude](../CLAUDE.md) there to keep one authoritative copy.
- Reviewed [PR #3](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/pull/3).
  Both CodeQL threads already had replies pointing to the credential handling fix in `352d674`.
- Ruff lint and formatting passed. All 63 tests passed under coverage with 92% combined
  coverage for the configured modules. Future agent use remains unverified.
