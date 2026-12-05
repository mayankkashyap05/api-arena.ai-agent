# Phase 5 gate — authorized Arena Agent Mode reasoning transport

Date: 2026-12-04 · Verdict: **GATE FAILED — `ARENA_UPSTREAM_BLOCKED` retained.**
Phase 6 (real upstream adapter) is therefore **not implemented**, per the work
order's own gate rule.

## Method

1. Re-read the project's standing gate criteria (`docs/arena-upstream-blockers.md`,
   Phase 3): all six unblock conditions must hold.
2. Bounded review of **public** information about Agent Mode (product blog,
   connector announcements, third-party project documentation).
3. **No Arena endpoint was contacted. No browser automation. No session material,
   cookies, or private traffic captured or replayed. No restricted internals
   reverse-engineered.** The standing constraint (never use `https://api.arena.ai`
   as an inference transport, no fallbacks) was not touched at any point.

## Findings (public information only)

| Source | What it establishes |
|---|---|
| Arena Agent Mode announcement (arena.ai blog, Jun 2026) | Agent Mode is an in-product feature of the web app with **built-in** tools (web search, image generation, coding, sandbox/bash). No programmatic interface for third-party gateways is documented. |
| Connector release coverage (Oct 2026) | Connectors (Gmail, GitHub, Linear, Notion, …) are OAuth-based, per-conversation, in-product integrations. Coverage notes explicitly state connector-specific scopes, rate limits, audit details and developer terms are **not published**. Nothing here is an external integration channel. |
| `Gandhara2077/arena-local-bridge` (third-party OSS) | A community "bridge" that drives Agent Mode sessions through a local OpenAI-compatible shim. Its own README states it **depends on Arena's web application and undocumented runtime behaviour**, reads run tokens from the page (Trigger.dev), and requires a logged-in account session. This is precisely an **unauthorized, reverse-engineered channel** — using it would violate both the work-order gate and the standing user constraints (no private-traffic capture/replay, no reverse engineering of restricted internals). Recorded as investigated-and-rejected, not as a candidate. |

No Arena-published developer documentation, API reference, integration terms, or
contract for an Agent Mode programmatic channel was found in this review.

## Verdict against the six gate conditions

| # | Condition (from `docs/arena-upstream-blockers.md`) | Status |
|---|---|---|
| 1 | Arena documents/contracts an authorized programmatic channel | **NOT MET** — nothing published |
| 2 | Channel accepts external tool definitions, returns structured tool requests with stable call ids | NOT_TESTED (no channel exists to test) |
| 3 | Channel accepts correlated external tool results and continues reasoning | NOT_TESTED |
| 4 | Hosted execution can be excluded | NOT_TESTED (Agent Mode's sandbox is core product behavior; the community bridge shows no exclusion mechanism) |
| 5 | Streaming/cancellation semantics specified | NOT_MET (undocumented at best) |
| 6 | Integration terms permit local-gateway use | NOT_MET (no terms published) |

## Consequences

* `ARENA_UPSTREAM_BLOCKED` **retained** — no new verifiable evidence changes it.
* Phase 6: **no adapter implemented** (would require inventing a wire format,
  which the work order forbids). `src/gateway/upstream/` keeps the deterministic
  Lab/Mock profiles; they are test doubles, not provider claims.
* The provider questionnaire (`docs/provider-questionnaire.md`) remains a draft.
  **Only the user may decide to submit it**; nothing was sent, and Arena support
  was not contacted.
* If Arena ever publishes an authorized channel, conditions 2–5 become testable
  against the existing `Upstream` interface without core changes.
