# Phase 4A — per-issue acceptance report

Every issue below follows the same contract: **reproduced? → root cause → correction →
regression test → result → limitation**. Evidence levels are stated per claim and never
combined: a passing unit test does not establish a working Windows script, and a mock
reply never establishes model behaviour.

Baseline for every reproduction: git commit `b979965`, tag `phase3-baseline`
(66 files, 98 tests). Reproduction transcript: `reports/phase4a/review-reproduction.json`.

---

## A. Mock behaviour depended on `_scenario` / `X-Mock-Scenario`

* **Reproduced?** YES. With tool definitions present but no scenario field, the gateway
  returned `200` with `content:[{"type":"text"}]`, `stop_reason:"end_turn"` and no
  `tool_use` block. Real clients never send `_scenario`.
* **Root cause.** Upstream selection was driven by a gateway-specific body field; the
  fixture and its control channel were the same object.
* **Correction.** New `claude-code-lab` profile (`src/gateway/upstream/lab.py`) that
  selects scenarios from (1) the client-declared tool registry and (2) keywords in the
  latest user message only. `_scenario` remains a **test-only** selector for the separate
  `mock` fixture; it is documented and never required.
* **Regression tests.** `tests/phase4a/lab_profile.py::LabProfileScenarios` — all
  CC-01..CC-12 plus `test_cc01_lab_ignores_scenario_field`, and
  `sessions.py::test_x_mock_scenario_header_has_no_effect`.
* **Result.** PASS (29 tests in the module; 3× repeat, zero flakes).
* **Limitation.** Keyword selection is deterministic, not semantic: unusual prompts fall
  back to CC-01 by design. The profile is a fixture, not a model.

## B. Session continuity required undocumented client behaviour

* **Reproduced?** YES. A tool result submitted without a session header returned
  `404 unknown_call_id`.
* **Root cause.** Results could only be correlated inside a session created by a custom
  header.
* **Correction.** `session_id_from()` accepts exactly the documented
  `x-claude-code-session-id`. Without it, calls live in a shared stateless bucket and are
  correlated by call id; full-history requests work with no header at all.
* **Regression tests.** `sessions.py` (documented header, no header, replay ×3, caps,
  duplicate ids, expiry, 8-thread race → exactly one acceptance).
* **Result.** PASS.
* **Limitation.** The stateless bucket cannot distinguish two clients that reuse the same
  call id concurrently; documented in `docs/phase4a-changes.md`. Call ids are client- or
  upstream-generated and effectively unique per turn.

## C. Historical replay vs conflict vs duplicate side effects

* **Reproduced?** YES. Replaying a conversation containing an already-accepted result
  returned `409 duplicate_result`, so any multi-turn client failed on the second request.
* **Root cause.** Every submission was treated as new.
* **Correction.** Replay-aware idempotency in `state.Store.submit_result` →
  `(call, replayed)`. Same `(call_id, payload_hash)` → acknowledged, not re-applied;
  different payload → `409 conflicting_result`; unknown → `404`; late-after-cancel → `409`;
  cross-session → reported as unknown (no existence leak).
* **Regression tests.** `lab_profile.py::HistoryReplayAndIdempotency` (8 tests) and
  the CLI native-Read round-trip (real client, real replay).
* **Result.** PASS.
* **Limitation.** Replay detection is hash-based over a canonical JSON encoding of the
  result payload; semantically equal but textually different payloads (whitespace) count
  as a conflict. Documented.

## D. Streaming tool arguments became actionable before validation

* **Reproduced?** YES. The baseline emitted `content_block_start` for a `tool_use` plus
  9 `input_json_delta` frames **before** erroring on schema violation.
* **Root cause.** The producer streamed tool blocks straight through.
* **Correction.** `GatedToolStream` buffers `ToolCallStarted` + deltas per call id
  (256 KiB cap, `max_tool_arg_bytes` enforced), validates the complete arguments against
  the client-declared schema at completion, and only then re-emits the block. Invalid
  arguments produce `ResponseFailed("invalid_tool_arguments")` with an explicit
  "call was withheld and never became actionable" message.
* **Trade-off.** Tool blocks are delayed until validation completes; text stays
  incremental. Documented in `docs/phase4a-changes.md`.
* **Regression tests.** `lab_profile.py::GatedStreaming` (5 tests) + protocol grammar
  tests + `http_hardening.py::test_oversized_tool_arguments_withheld`.
* **Result.** PASS — zero `tool_use` blocks reach the client for invalid/oversized args.
* **Limitation.** Validation is structural (types, required, enum, additionalProperties,
  size). It cannot judge whether arguments are *semantically* safe; that stays the
  client's permission decision.

## E. Cancellation was inconsistent across paths

* **Reproduced?** YES (by code inspection + live probes): five divergent cancel paths,
  some store-only, some producer-only; a disconnect left the producer sleeping.
* **Root cause.** Each transport handled cancellation its own way; no shared primitive.
* **Correction.** Single `Gateway.cancel_turn(session, turn, reason)` used by admin
  routes, disconnect watcher, heartbeat/write failure, timeout, producer exception,
  queue cancel, pending-result cancel and shutdown. It sets the turn event, cancels the
  queue, cancels the upstream producer, moves pending calls to `CANCELLED`, and
  unregisters the turn idempotently.
* **Regression tests.** `tests/phase4a/cancellation.py` (9 tests): admin, idempotency,
  disconnect, writer failure, pending calls, per-session isolation, shutdown, clean-EOF
  regression, registry-drained-to-zero.
* **Result.** PASS, including a real SIGINT against Claude Code 2.1.197
  (`reports/phase4a/cc-cli-results.json`, item 5).
* **Limitation.** Cancellation cannot undo side effects already performed by the client
  (e.g. a file the user approved). The gateway never claims otherwise.

## F. Portability

* **Reproduced?** YES. Hard-coded `/home/user/review/api-anything` in a test, `node<22`
  assumption in a report generator, a Debian string baked into report metadata, and
  PowerShell scripts that put the token on the command line with no PID handling.
* **Correction.** Dynamic discovery (`tests/groups.py`), dynamic environment metadata,
  Node capability probe, new `windows/` package (START/STOP/TEST) with token files,
  port-conflict handling, PID identity checks and no system-wide changes; `scripts/*.ps1`
  become thin shims.
* **Regression tests.** `tests/phase4a/portability.py` (10 tests), including static checks
  of every PowerShell script (no `Set-ExecutionPolicy`, no firewall rules, `icacls` on
  token files, identity check before kill).
* **Result.** PASS on Linux for static checks and dynamic detection.
* **Limitation.** **The PowerShell scripts were not executed on Windows** in this
  environment (NOT_TESTED). `tests/phase4a/portability.py` proves properties of the text,
  not runtime behaviour on Windows. `TEST-GATEWAY.ps1` is the acceptance gate there.

## G. Test-count reproducibility

* **Reproduced?** YES. Baseline: 98/98 when `anthropic`+`openai` are installed, and
  92 pass + 6 errors when they are not, because `test_mcp_sdk` imports those SDKs.
  A single headline "98" hid an environment dependency.
* **Correction.** Stratified groups A–F with recorded skip reasons, repeated runs, flake
  detection, environment snapshot in every report (`scripts/run-tests.py`).
* **Results (this environment).**

| Group | Tests | Status | Skips | Flaky (3 runs) |
|---|---|---|---|---|
| A core (stdlib) | 117 | PASS | 0 | 0 |
| B official SDKs | 9 | PASS | 0 | 0 |
| C api-anything inspection | 5 | PASS | 2 (Node 20.20.2 < 22.13.0 → BLOCKED) | 0 |
| D Claude Code CLI | external harness | 9 PASS / 3 NOT_TESTED | — | — |
| E official MCP SDK | real-SDK client | PASS | 0 | 0 |
| F Windows static | inside A | PASS (static only) | — | — |

* **Limitation.** Group counts are environment-specific by construction. The archive-level
  rerun (clean extraction, no SDKs) is reported in `reports/phase4a/clean-archive.md`.

---

## What was *not* fixed (and why)

* No reasoning, thinking, prompt caching or server-side tools: explicitly unsupported and
  advertised as such in `/health`. A mock cannot honestly implement them.
* No live provider integration of any kind. The gateway never contacts a real model.
* API Anything execution: Node 20.20.2 is below its `>=22.13.0` engine requirement. No
  bypass was attempted; it remains BLOCKED and optional.
