# SPEC-01: Agent Software Factory — PR-Lifecycle Review & Durable Claims Board

**Author:** Adam Schoen (vision) · drafted with Claude
**Date:** 2026-12-23
**Status:** Draft (contracts are **proposed**; the existing DO board/relay lives outside this repo and has not been reviewed for this draft)
**Reviewers:** Adam Schoen
**Related specs:** SPEC-02 (context primitives), SPEC-03 (produces the PRs this pipeline reviews)
**Tracks:** [`ROADMAP.md`](../../ROADMAP.md) track F (factory), milestones F1–F4

---

## Context

The larger goal is a software-delivery pipeline in which agents do most of the work and humans stay
in the loop where it matters. The pipeline stages are:

1. **Brainstorm and plan.** A frontier-tier model works with the user in office-hours, eng, CEO, and
   design review sessions to produce the plan and architecture.
2. **Plan to specs.** The plan is turned into concrete specs.
3. **Specs to tasks.** Specs become TODOs and tasks.
4. **Implement.** An agent harness with a QA loop implements the tasks.
5. **PR-lifecycle review.** This is the part already in progress.
   - Before a PR opens, cross-agent "family" review rounds run, with reviewers drawn from different
     model families and harnesses.
   - The PR then opens with its findings tracked in a central, durable store: Cloudflare Durable
     Objects (DO) Workers, relay claims, and shared context.
6. **Don't block CI/CD.** Code that passes the bar keeps moving onto integration branch(es). The hard
   human look is reserved for production deployments, and for staging on larger projects (bigger
   architecture, more users, more load, more components).

The **DO board/relay** is for agents as the primary audience. It is the source of truth and the shared
context across platforms, worktrees, environments, harnesses, agents, PRs, and inference providers. It
serves humans ("organics") and agentic LLMs and GPTs alike. It also fronts a steady queue of GitHub
issues.

This repo's role: the chatcomp utility (SPEC-02) is the context-management primitive. SPEC-03
produces PRs that enter this pipeline at stage 5. This spec defines the review and claims behavior
those PRs rely on. The board's implementation is expected to live in its own Workers repo, so
everything below is a contract to reconcile against what already exists.

## Functional Requirements

### Claims board (Durable Object)

- FR-1: The board MUST represent each unit of work as a **Work Item**, linked to at most one GitHub issue and at most one PR, with a lifecycle: `open → claimed → in_progress → in_review → ready → merged | closed`.
- FR-2: An agent MUST be able to **claim** an open Work Item atomically. Two concurrent claims for the same item MUST result in exactly one success. *(Each item, or each repo, is backed by a DO, which gives single-threaded consistency. Verify against the existing relay.)*
- FR-3: A claim MUST carry a lease (`ttl_s`) and MUST be renewed by heartbeat. An expired lease MUST return the item to `open` and record the expiry.
- FR-4: The board MUST record each claimant's identity as `{agent_family, model, harness, environment, worktree?, human?}`, so that "family" diversity can be enforced and audited.
- FR-5: The board MUST store **Findings** from review rounds against a Work Item or PR. Each finding records its severity, file, line, summary, reviewer identity, and status (`open | fixed | wontfix | dismissed`).
- FR-6: The board MUST expose a **shared context** document per Work Item: an append-only log of notes, decisions, and links that any claimant can read and append to.
- FR-7: The board MUST mirror GitHub issue and PR state through webhooks, so that the board and GitHub converge. GitHub remains the source of truth for code. The board is the source of truth for claims and findings.

### Pre-open review rounds

- FR-8: Before a PR opens, the pipeline MUST run at least one review round, with reviewers from N ≥ 2 distinct `agent_family` values that differ from the author's family. N is configurable per repo.
- FR-9: Each review round MUST post its findings to the board (FR-5), and MUST produce a round summary: counts by severity, reviewers, and duration.
- FR-10: The author agent MUST address each `important` finding by fixing it or by marking it `wontfix` with a reason before the PR opens. The pipeline MUST allow configurable `max_rounds` (default 3).
- FR-11: When the PR opens, its body MUST link the board Work Item and include the findings summary. Unresolved findings MUST remain visible on the PR.

### Gates

- FR-12: Merges to integration branches MUST NOT wait for a human when all of these hold: CI passes, there are no open `important` findings, and the repo's review bar is met.
- FR-13: Promotion to production, and to staging on repos flagged `large`, MUST require explicit human approval recorded on the board.
- FR-14: The board SHOULD expose a queue view: open Work Items ordered by priority and age, filterable by repo, label, and the family eligible to claim.

## Non-Functional Requirements

- NFR-1 (Consistency): Claims MUST be linearizable per Work Item, with no double-claims under concurrent requests.
- NFR-2 (Latency): Claim and heartbeat calls MUST complete in under 300 ms p95 from a US/EU client.
- NFR-3 (Durability): Findings and context logs MUST survive Worker restarts and redeploys. That means DO storage, with no in-memory-only state. *(Verify: DO SQLite storage limits for long context logs; spill to R2 if needed.)*
- NFR-4 (Security): Every write MUST be authenticated per agent identity (token scoped to repo). GitHub webhooks MUST be signature-verified.
- NFR-5 (Portability): The API MUST be plain HTTPS+JSON, so that any harness can use it: Claude Code, an Agents SDK, `claude -p`, other providers' agents, shell scripts, or this utility. An MCP server wrapper SHOULD be provided.

## Acceptance Criteria

### AC-1: Atomic claim (FR-1, FR-2, NFR-1)
Given an `open` Work Item
When two agents POST a claim simultaneously
Then exactly one receives 200 with a lease, the other receives 409, and the item is `claimed`

### AC-2: Lease expiry (FR-3)
Given a claimed item with `ttl_s=60`
When no heartbeat arrives for 60 s
Then the item returns to `open` and its context log records `lease_expired` with the prior claimant

### AC-3: Identity recorded (FR-4)
Given a claim from `{agent_family:"anthropic", model:"claude-opus-5-5", harness:"claude-code"}`
When the item is read
Then the claimant identity is returned verbatim

### AC-4: Family-diverse review (FR-8, FR-9)
Given an author of family `anthropic` and `N=2`
When a review round runs
Then the findings come from two or more reviewers whose families are not `anthropic`, and a round summary is stored

### AC-5: Findings gate PR open (FR-10, FR-11)
Given an open `important` finding
When the author attempts to open the PR
Then the pipeline blocks until the finding is `fixed` or `wontfix` with a reason, and the opened PR body links the Work Item and summary

### AC-6: Integration does not wait for a human (FR-12)
Given CI is green and there are no open `important` findings
When the PR targets `feat/integration`
Then it is mergeable without a human approval recorded on the board

### AC-7: Production requires a human (FR-13)
Given a promotion to `production`
When no human approval exists on the board
Then the gate reports `blocked: human-approval-required`

### AC-8: GitHub sync (FR-7, NFR-4)
Given a signed `pull_request.closed` webhook with `merged=true`
When the board receives it
Then the linked Work Item becomes `merged`. An unsigned webhook is rejected with 401

### AC-9: Shared context (FR-6, NFR-3)
Given two agents appending notes to the same item
When the Worker is redeployed
Then both notes are present, in order

### AC-10: Findings stored and queue view (FR-5, FR-14)
Given a review round posts a finding with severity `important` on `app.py:42`
When an agent of an eligible family requests `GET /items?repo=r&family=openai`
Then the finding is retrievable with all FR-5 fields, and the queue lists open items ordered by priority, then age

## Edge Cases

- EC-1: A claimant crashes mid-task. The lease expires (FR-3), and any partial branch is recorded in context for the next claimant.
- EC-2: A GitHub webhook is delivered twice. Processing is idempotent by delivery ID.
- EC-3: Reviewer families are unavailable (provider outage), so fewer than N reviewers exist. The round is marked `degraded`, the PR may open labelled `review-degraded`, and the integration auto-merge (FR-12) is disabled for it.
- EC-4: A finding references a line that no longer exists after a fix. Keep the finding and mark its `anchor` stale.
- EC-5: The board is unreachable from a harness. The harness proceeds locally, queues writes, and replays them in order. SPEC-03 FR-15 labels the PR `review-pending`.
- EC-6: A human and an agent claim the same item. A human claim MAY pre-empt an agent claim, which is recorded as `preempted`.

## API Contracts

Proposed relay HTTP API (to reconcile with the existing Worker):

```
POST   /items                       create Work Item
GET    /items?repo=&status=&family= queue view (FR-14)
GET    /items/:id
POST   /items/:id/claim             body: { identity, ttl_s } → 200 lease | 409
POST   /items/:id/heartbeat         body: { lease_id } → 200 | 410 expired
POST   /items/:id/release           body: { lease_id, outcome }
POST   /items/:id/context           append note
POST   /reviews                     start round for item/PR
POST   /reviews/:id/findings        add findings
PATCH  /findings/:id                update status
POST   /gates/:item/approve         human approval (FR-13)
POST   /webhooks/github             signed GitHub events
```

```typescript
interface Identity {
  agent_family: string;   // "anthropic" | "openai" | "google" | "human" | ...
  model?: string;
  harness?: string;       // "claude-code" | "agents-sdk" | "chatcomp" | ...
  environment?: string;
  worktree?: string;
  human?: string;         // GitHub login when agent_family == "human"
}

interface WorkItem {
  id: string;
  repo: string;
  issue?: number;
  pr?: number;
  status: "open" | "claimed" | "in_progress" | "in_review" | "ready" | "merged" | "closed";
  priority: number;
  claim?: { lease_id: string; identity: Identity; expires_at: string };
  flags: { large?: boolean };
}

interface Finding {
  id: string;
  item_id: string;
  review_id: string;
  severity: "important" | "pre_existing" | "nit";
  file?: string;
  line?: number;
  summary: string;
  reviewer: Identity;
  status: "open" | "fixed" | "wontfix" | "dismissed";
  reason?: string;
}

interface ErrorResponse { error: string; code: "conflict" | "expired" | "unauthorized" | "not_found" | "invalid" }
```

## Data Models

| Entity | Storage | Key fields | Constraints |
|---|---|---|---|
| WorkItem | DO per repo (SQLite) | id, repo, status, claim | one active claim |
| Claim | row in WorkItem DO | lease_id, identity, expires_at | linearizable writes |
| Review | WorkItem DO | id, item_id, round, reviewers[], summary | ≥ N families |
| Finding | WorkItem DO | id, severity, status, anchor | status transitions logged |
| ContextEntry | WorkItem DO (spill to R2) | seq, author, ts, body | append-only |
| Approval | WorkItem DO | gate, human, ts | human identity required |
| WebhookDelivery | WorkItem DO | delivery_id | unique, idempotency |

## Out of Scope

- OS-1: Implementing the board in this repo. It belongs in its own Workers project. This repo only consumes it (SPEC-03 FR-15).
- OS-2: Replacing GitHub Issues or Projects as the human-facing tracker. The board mirrors them.
- OS-3: Stages 1–4 of the pipeline (brainstorm → spec → tasks → harness). They will be specified separately, and this repo's spec-driven docs are an instance of stage 2.
- OS-4: Cost accounting across inference providers.
- OS-5: Auto-promotion to production. It always needs a human (FR-13).

## Open Questions

1. Where does the existing DO board/relay live? Which of the endpoints above already exist under other names?
2. DO granularity: one DO per repo (proposed: simple queue queries) or one per Work Item (maximum isolation)?
3. How are agent identities issued and authenticated: per-harness tokens, GitHub App installation tokens, or both?
4. What is the default review bar per repo (N families, `max_rounds`, which severities block)?
5. Should findings sync back as PR review comments, or stay board-only with a single summary comment?
