# SPEC-03: The App Is the IDE (Self-Modifying Harness, v0)

**Author:** Adam Schoen (vision) · drafted with Claude
**Date:** 2026-12-23
**Status:** Draft
**Reviewers:** Adam Schoen
**Related specs:** SPEC-02 (prerequisite: sessions, codecs, command registry, structured client), SPEC-01 (review + claims board that Part II hands off to)
**Tracks:** [`ROADMAP.md`](../../ROADMAP.md) milestones M6 (Part I) and M7 (Part II)

---

## Context

The end goal is that the application *is* the IDE and harness. In a normal chat-completions
conversation, the message history carries a version of the program's own source code, along with
the context and request needed to change it. The model replies with the change. The app saves that
change as a git artifact in a new worktree: diffs, git patches, or both. This is meant to be the most
elementary working version of the idea. It has to start somewhere, and this utility is where the
context-management primitives already live.

**Part I (M6), single-repo loop.** The user asks for a change from inside the REPL. The app packs the
relevant source into context, requests **structured output**, and receives three things. The first is
human-readable markdown: an explanation that also serves as documentation and as a fallback when a
patch needs another pass. The second is one or more unified diffs. The third is metadata. The app
validates and applies the patch in a fresh `git worktree` on a new branch, and never touches the
user's working checkout.

**Part II (M7), the multi-component CI/CD loop.** Patches are applied, tested, and reviewed. They are
then opened as a PR against a `feat/integration` branch on the main or secondary checkout. The review
pre-flight and the claims board are SPEC-01. The user "relaunches to update": the running app pulls
the merged code, and the next version of the program is live. That version was written by an LLM
during a conversation powered by the previous version of the same code.

What exists today: the request/streaming client (`openai-ccc-messaging-loop.py:210-294`), the history
classes, and a design for `@`-file references (`add_file_reference_output.json`). Nothing yet does
structured output, patch validation, or git operations. SPEC-02 must land first. This spec depends on
its session files (for an audit trail), its codec registry, its REPL command registry (FR-35), and its
separation of request building from transport (FR-36).

## Functional Requirements

### Part I: Request → patch → worktree

- FR-1: The REPL MUST provide `/change <request>`, which builds a code-change request from the current history plus a **source pack**.
- FR-2: The source pack MUST be built from an explicit file set. The default is the `chatcomp` package files tracked by git. It can be overridden with `/change --files <glob>…` or with `@` mentions (ROADMAP M3). Each file MUST be included with its repo-relative path and the commit SHA it was read at.
- FR-3: The app MUST refuse to build a source pack that exceeds a configurable token budget (`--ide-max-context-tokens`). It MUST report which files to drop. It MUST NOT silently truncate.
- FR-4: The app MUST request structured output conforming to the `ChangeSet` schema (see API Contracts). It uses `response_format={"type":"json_schema",…}` when the provider supports it. Otherwise it falls back to a fenced-block protocol (`~~~patch path=…` blocks plus a `~~~json meta` block) that is parsed the same way. *(Verify: json_schema support per provider and model.)*
- FR-5: The markdown explanation in the response MUST be saved to the session (`changes/<n>/EXPLANATION.md`), whether or not the patch applies.
- FR-6: Each patch MUST be validated with `git apply --check` against the base SHA recorded in the source pack before it is applied anywhere.
- FR-7: A validated ChangeSet MUST be applied in a new worktree at `<worktrees_root>/<session_id>-<n>`, on a new branch `ide/<session_id>-<n>`, created from the recorded base SHA. The user's current worktree and branch MUST NOT be modified.
- FR-8: Applied changes MUST be committed in the new worktree. The commit message comes from `ChangeSet.title` and `ChangeSet.summary`, with trailers recording the model, the session ID, and the ChangeSet index.
- FR-9: The app MUST save each ChangeSet's artifacts to the session directory as `changes/<n>/changeset.json`, `changes/<n>/*.patch` (`git format-patch` output after commit), and `changes/<n>/combined.diff`.
- FR-10: If validation fails, the app MUST offer `/change --retry`. A retry sends the failing patch, the `git apply` error, and the current file contents with surrounding context back to the model. The number of retries MUST be capped by `--ide-max-retries` (default 2).
- FR-11: `/changes` MUST list the ChangeSets in the session with their status (`proposed`, `invalid`, `applied`, `tested`, `failed-tests`, `pr-opened`, `merged`, `discarded`). `/change show <n>` MUST render the diff and explanation.
- FR-12: `/change discard <n>` MUST remove the worktree and delete its branch only if the branch was never pushed. It MUST ask for confirmation.

### Part II: Test → review → PR → relaunch

- FR-13: After applying, the app MUST run a configurable test command (`--ide-test-cmd`, default `pytest -q`) in the worktree and record the exit code and the tail of the output in `changeset.json`.
- FR-14: `/change pr <n>` MUST push the branch and open a PR against a configurable integration branch (`--ide-integration-branch`, default `feat/integration`) using `gh`. The PR body is built from the explanation, the test results, and the session link.
- FR-15: Before opening the PR, the app SHOULD run the SPEC-01 pre-open review round and attach its findings ID to the PR body. If the SPEC-01 board is unreachable, the PR still opens, labelled `review-pending`.
- FR-16: `/relaunch` MUST pull the integration branch into the checkout the app runs from, but only when that checkout is clean. It then re-executes the process (`os.execv`) with the same arguments plus `--resume <current session>`.
- FR-17: The app MUST NOT merge PRs itself. Merging is a human or CI decision, as SPEC-01 defines.

## Non-Functional Requirements

- NFR-1 (Safety): No git operation MAY touch the user's primary worktree, except `/relaunch`'s `git pull --ff-only` on a clean tree. Every write goes to a worktree created by FR-7.
- NFR-2 (Auditability): Every ChangeSet MUST be reproducible from the session directory alone: the request, the source pack manifest with SHAs, the raw model response, the patches, and the test output.
- NFR-3 (Security): Model-supplied paths MUST be confined to the worktree root. A path that resolves outside it (via `..`, an absolute path, or a symlink) MUST be rejected. Test commands MUST run with the worktree as CWD and MUST NOT receive the API key in their environment.
- NFR-4 (Latency): Excluding model time, packing, validating, applying, and committing a ChangeSet of 10 files or fewer MUST take under 3 s.
- NFR-5 (Robustness): Malformed structured output MUST produce an `invalid` ChangeSet with the parse error recorded. It MUST never cause an unhandled exception in the REPL.

## Acceptance Criteria

### AC-1: Change request produces a saved ChangeSet (FR-1, FR-2, FR-4, FR-5)
Given a clean repo at SHA `X` and a running REPL
When the user enters `/change add a --version flag`
Then `changes/1/changeset.json` exists with `base_sha == X`, one or more patches, and a non-empty `EXPLANATION.md`

### AC-2: Budget enforcement (FR-3)
Given `--ide-max-context-tokens 1000` and a source pack larger than that
When `/change …` runs
Then no request is sent and the app lists files by token size with a suggestion to narrow the set

### AC-3: Valid patch applies in a new worktree only (FR-6, FR-7, FR-8, NFR-1)
Given a ChangeSet that passes `git apply --check`
When it is applied
Then branch `ide/<session>-1` exists with one commit carrying the model and session trailers, and `git status` in the primary worktree is unchanged

### AC-4: Artifacts saved (FR-9, NFR-2)
Given an applied ChangeSet
When the user inspects `changes/1/`
Then `changeset.json`, `combined.diff`, and one or more `*.patch` files from `git format-patch` exist, and applying `combined.diff` to `base_sha` reproduces the commit tree

### AC-5: Retry on invalid patch (FR-10)
Given a ChangeSet whose patch fails `git apply --check`
When the user runs `/change --retry`
Then the follow-up request includes the error text and the current file contents, and after `--ide-max-retries` failures the status is `invalid`

### AC-6: Listing and discard (FR-11, FR-12)
Given two ChangeSets, one applied and one invalid
When the user runs `/changes` and then `/change discard 1` and confirms
Then both are listed with their statuses, and the worktree and unpushed branch for 1 are removed

### AC-7: Tests recorded (FR-13)
Given `--ide-test-cmd "pytest -q"`
When a ChangeSet is applied
Then `changeset.json.tests` contains `exit_code` and `output_tail`, and the status is `tested` or `failed-tests`

### AC-8: PR to integration branch (FR-14, FR-15, FR-17)
Given a `tested` ChangeSet and an authenticated `gh`
When the user runs `/change pr 1`
Then a PR targets `feat/integration`, its body contains the explanation and test summary, and the app never calls a merge

### AC-9: Relaunch (FR-16)
Given the integration branch has advanced and the running checkout is clean
When the user runs `/relaunch`
Then the checkout fast-forwards, the process re-executes, and the new process resumes the same session history

### AC-10: Path confinement (NFR-3)
Given a ChangeSet whose patch targets `../../etc/hosts`
When it is validated
Then it is rejected as `invalid` with reason `path-escape`, and no file outside the worktree is touched

### AC-11: Malformed output (NFR-5, FR-4)
Given a response that is neither valid JSON-schema output nor a fenced-block protocol response
When it is parsed
Then the ChangeSet is `invalid` with a `parse_error`, the raw response is saved, and the REPL stays responsive

## Edge Cases

- EC-1: The primary worktree has uncommitted changes. Part I still works, because worktrees branch from the recorded `base_sha`. `/relaunch` refuses and explains why.
- EC-2: `base_sha` is no longer reachable, for example after a force-push. Re-pack from current `HEAD` and warn that the model saw stale code.
- EC-3: The model returns a patch for a file that wasn't in the source pack. Allow it only for new files. Reject modifications to unseen files (`unseen-file`).
- EC-4: Binary files in the source pack. Exclude them and list them in the manifest as `skipped: binary`.
- EC-5: `gh` is not installed or not authenticated. `/change pr` fails with an actionable message, and the ChangeSet stays `tested`.
- EC-6: The test command hangs. Kill it after `--ide-test-timeout` (default 300 s) and record status `failed-tests`, reason `timeout`.
- EC-7: The worktree path already exists from a crashed run. Use the next free `<n>`, and never reuse or overwrite an existing path.
- EC-8: `/relaunch` while a streaming response is in flight. Refuse until the turn completes.
- EC-9: The provider does not support `json_schema` and the model also ignores the fenced-block protocol. The ChangeSet is `invalid`, with the explanation still saved (FR-5).

## API Contracts

Structured output schema requested from the model (proposed):

```typescript
interface ChangeSet {
  title: string;                 // ≤ 72 chars, becomes commit subject
  summary: string;               // commit body
  explanation_markdown: string;  // saved as EXPLANATION.md
  base_sha: string;              // echoed from the source pack
  patches: FilePatch[];
  tests_suggested?: string[];    // optional commands/tests the model recommends
}

interface FilePatch {
  path: string;                  // repo-relative, POSIX separators
  op: "modify" | "create" | "delete" | "rename";
  new_path?: string;             // for rename
  unified_diff: string;          // git-style, ≥3 lines context
}
```

Internal record persisted per ChangeSet:

```typescript
interface ChangeSetRecord {
  index: number;
  status: "proposed" | "invalid" | "applied" | "tested" | "failed-tests" | "pr-opened" | "merged" | "discarded";
  request: string;
  source_pack: { base_sha: string; files: { path: string; sha: string; tokens: number }[] };
  changeset?: ChangeSet;
  raw_response_path: string;
  worktree?: string;
  branch?: string;
  commit_sha?: string;
  tests?: { cmd: string; exit_code: number; output_tail: string; duration_ms: number };
  pr?: { url: string; number: number; base: string };
  review?: { board_finding_id?: string; status: "passed" | "findings" | "pending" | "skipped" };
  errors: { stage: string; message: string }[];
}
```

External commands invoked (no HTTP surface of its own): `git worktree add`, `git apply --check`, `git apply`, `git commit`, `git format-patch`, `git push`, `gh pr create`. The SPEC-01 board is called over HTTP (`POST /reviews` on the relay, proposed in SPEC-01).

## Data Models

**Session additions** (`<session>/changes/<n>/`)

| File | Type | Constraints |
|---|---|---|
| `changeset.json` | ChangeSetRecord | rewritten atomically on each status change |
| `request.md` | text | the user's request + pack manifest |
| `raw_response.txt` | text | exact model output |
| `EXPLANATION.md` | markdown | from `explanation_markdown` or fenced fallback |
| `combined.diff` | unified diff | all patches concatenated |
| `NNNN-*.patch` | git format-patch | present once committed |

**Config**

| Key | Type | Default |
|---|---|---|
| `ide.worktrees_root` | path | `<repo>/../<repo>-worktrees` |
| `ide.max_context_tokens` | int | 60000 |
| `ide.max_retries` | int | 2 |
| `ide.test_cmd` | string | `pytest -q` |
| `ide.test_timeout_s` | int | 300 |
| `ide.integration_branch` | string | `feat/integration` |

## Out of Scope

- OS-1: Autonomous multi-step agent loops (plan → edit → test → re-edit without the user). v0 is one user request per ChangeSet. The SPEC-01 harness owns autonomy.
- OS-2: Automatic merging. It is a human or CI decision (FR-17).
- OS-3: Editing non-git projects. Git is required.
- OS-4: Embedding-based retrieval to choose files. v0 uses explicit globs and `@` mentions. The custom RAG project comes later.
- OS-5: A GUI or editor integration. The REPL is the IDE for v0.
- OS-6: Hot-reloading code without a process re-exec. `/relaunch` uses `execv` for simplicity and correctness.

## Open Questions

1. Worktree root: a sibling directory (proposed) or `.worktrees/` inside the repo, which would need a `.gitignore` entry?
2. Is `feat/integration` the canonical integration branch name across projects, or should it be per-repo config only?
3. Should Part II's test step run locally (proposed for v0) or be delegated to CI on the pushed branch?
4. Diffs, patches, or both: this spec saves both. Is `git format-patch` (mbox) the format SPEC-01's reviewers want to consume?
