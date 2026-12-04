# Regression report — Phase 4A

All numbers come from `reports/phase4a/test-groups.json` (machine-generated), each group
run **three times** in the final pass. No test was deleted to improve a pass rate.

| Group | Scope | Tests | Result (3 runs) | Skips | Flaky |
|---|---|---|---|---|---|
| A | core, stdlib only | 117 | PASS ×3 | 0 | 0 |
| B | official anthropic 2.17.0 / openai 3.63.0 SDKs | 9 | PASS ×3 | 0 | 0 |
| C | api-anything pinned inspection | 5 | PASS ×3 | 2 (Node BLOCKED) | 0 |
| D | Claude Code CLI 2.1.197 harness | 12 items | 9 PASS, 3 NOT_TESTED | — | — |
| E | official MCP SDK 2.3.0 client | 1 | PASS ×3 | 0 | 0 |
| F | Windows package (static) | in A (10) | PASS ×3 | — | 0 (static only) |

## Coverage highlights (group A)

* **Protocol grammar**: message_start/stop, block pairing, stop reasons, named ping,
  beta header passthrough, error shapes; OpenAI chat `[DONE]`, Responses typed events
  with monotonic sequence numbers.
* **Idempotency**: replay ack, conflict 409, unknown 404, cross-session 404-without-leak,
  late-after-cancel 409, 8-thread race → exactly one acceptance.
* **Gating**: invalid args and oversized args never yield a `tool_use` block.
* **Cancellation**: 9 paths, idempotent, per-session isolation, clean-EOF regression.
* **HTTP hardening**: duplicate/conflicting CL, TE rejection, malformed JSON, invalid
  UTF-8, 413, slow body 408, thread cap 503 + recovery, admin isolation.
* **Security**: loopback enforcement, token files (0600), redaction, no exec/network
  surface in source.

## Honest caveats

* Group counts are environment-specific; a clean environment yields fewer *executed* tests
  and more *documented skips* — by design.
* Windows scripts and Claude Desktop remain NOT_TESTED (see remaining-blockers.md).
* The CLI harness is separate evidence (`cc-cli-results.json`), not part of these counts.
