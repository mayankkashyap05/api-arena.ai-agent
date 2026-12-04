# Phase 4A — executive summary

## Outcome

The Phase 3 gateway was recovered, frozen as `phase3-baseline` (`b979965`), and every
review finding (A–G) was **reproduced before being fixed**. The gateway core was rebuilt
around four primitives: replay-aware state, a single cancellation path, gated tool
streaming, and documented session identifiers. A new deterministic profile
(`claude-code-lab`, CC-01…CC-12) lets real clients exercise tool lifecycles without any
provider.

## Evidence that matters

* **Real Claude Code CLI 2.1.197** ran against the mock gateway over loopback: plain text,
  a full native `Read` round-trip (client read the file; the gateway echoed the result),
  permission boundary respected without bypass flags, SIGINT cancellation converged on
  `cancel_turn`, and a clear CC-11 answer when a tool was missing. 9 PASS / 3 NOT_TESTED.
* **The CLI run found a real bug the unit tests missed**: a clean EOF after `message_stop`
  was treated as a disconnect, cancelling the just-issued tool call. Fixed and covered by
  a regression test.
* **130 tests across four executed groups, 3× each, zero flakes.** Core (117) needs only
  the standard library; the clean archive reproduces it.
* **Zero external network traffic.** The gateway has no outbound socket capability; the
  CLI ran under a `socket.connect` blocker.

## What is not claimed

Windows scripts (static only), Claude Desktop, CLI-driven MCP, and API Anything runtime
are **NOT_TESTED/BLOCKED** — listed with closure steps in `remaining-blockers.md`.
The mock does not reason; it answers deterministically and says so on every line.

## Where to look first

1. `acceptance-report.md` — per-issue contract.
2. `cc-cli-results.json` — what a real client actually did here.
3. `remaining-blockers.md` — the honest edges.
