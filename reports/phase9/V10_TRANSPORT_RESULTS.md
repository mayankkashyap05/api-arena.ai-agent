# V10 transport and mediation evidence

Date: 2026-12-05. Baseline `bfaf1b41082fb3e7cf0db58167445b7554c017f4`; current branch arena/44fad694-api-arena-ai-agent; PR #2 verified OPEN before editing. Clean tree and remote HEAD matched baseline. Bridge: 42/42 previous inventory hashes unchanged.

## Implemented, not simulated IPC

`docs/WORKER_TRANSPORT.md` defines the actual private-pipe v1 schema and process lifecycle. `worker.py` launches the owned `owned_worker.py` using the same Python interpreter, with no shell, network listener or inherited gateway token. The child retains pending names/result digests/issued fingerprints/turn IDs across HTTP requests. `checked_events` is now used on decoded pipe traffic, not presented as the transport itself.

Evidence: mandatory Group A `worker_transport` module, official SDK worker subclasses in Group B, actual API Anything MCP test in Group C. All three HTTP adapters carry text and streaming tools over real pipes. Controlled clients generate fresh values after receiving tool requests; sequential continuation derives the second path from an accepted first result. The worker cannot read the client's fixture. MCP test discovers the real project fixture descriptor, performs exactly one actual tools/call, checks one audit line, and verifies final continuation plus no operation on replay. API Anything uses the actual pinned MCP call_operation schema and owned local health endpoint, carrying its fresh process nonce back through the worker.

## Actual execution

Clean archived baseline (not a branch switch): A=177/B=9/E=1 PASS, zero skips. V10 final: A=200/B=18/C=8/E=1 PASS **twice**, zero failures/errors/skips/flakes. Exact test IDs, environment, group durations and both runs are in V10_BASELINE_RESULTS.json and V10_REGRESSION_RESULTS.json. Subtests/repetitions are not counted as separate test methods. Node local bridge suite 33 PASS; no bridge install/transport. Python compileall PASS. Windows/packaging CI status is recorded separately after completed remote execution.

Failures during development were not ignored: the old no-subprocess security assertion detected the new launch. It now permits only the worker.py Popen location, while retaining shell/eval and outbound-network restrictions; the owned command is fixed in runtime configuration. Early cancellation test observed `failed` before process reaping completed; it now waits for process exit. Cross-protocol duplicate tests exposed shared stateless identity; provider sessions are now scoped to credential/protocol/model. Initial test-helper JSON serialization/constructor mistakes were corrected and full suites rerun. One initial runner command used separated group letters and was rejected by argparse; no tests counted from it.

## Failure and replay qualification

Actual child missing/start failure, timeout/slow initialization, unsupported version/capability, invalid JSON, partial/oversized line, duplicate/unknown event, queue flooding and unexpected exit all fail explicitly and reap the process. Shutdown sends an acknowledgement protocol and joins tracked threads. Cancellation is verified directly and through all three HTTP surfaces; actual HTTP disconnect is tested. Windows CI adds a real child PID/reaping assertion. Worker generation does not reconnect/fallback after failure.

Known call/result replay, pending transcript replay, lost initial HTTP response, old results after gateway restart, fresh repeated instruction, independent identical operations and cross-session result rejection are covered. A lost response is not automatically retried. Headerless initial identical requests are conservatively ambiguous. A new initial request after a gateway restart without historical evidence is inherently indistinguishable from a new operation: no durable exactly-once claim is made. Process cancellation affects all worker sessions; independent per-session cooperative cancellation and reconnect/resume are explicitly NOT supported.

## Completion gates (evidence levels)

| Criterion | Current classification |
|---|---|
| A Real bidirectional worker transport | PASS — actual subprocess/private pipes |
| B HTTP-to-worker mediation | PASS — three adapter HTTP tests and official SDKs |
| C Correlated external results | PASS — worker and Store checks, schema gating |
| D Data-dependent continuation | PASS — fresh controlled values and API/MCP results |
| E Three worker-backed protocols | PASS — nonstreaming and streaming tool round trips |
| F Cancellation and cleanup | PASS for documented process-scoped cancellation; no reconnect/resume |
| G Duplicate-operation safety | PASS for tested in-generation replay/uncertainty contract; no exactly-once/restart guarantee |
| H Bounded tracing | PASS — concurrent rotation/privacy/protection tests |
| I Practical supply-chain review | PASS for available checks; known optional vulnerabilities remain documented |
| J Windows CI and release | PASS — completed run 47495250021 at 5c4da8f; hosted Windows, not installed Desktop |
| K Actual Windows/Desktop | NOT_TESTED — user/Codex responsibility |
| L Authorized Arena contract | BLOCKED — not established |
| M Actual Arena-powered Desktop | BLOCKED — not implemented or tested |

## Hosted Windows correction

Instrumented Windows CI identified a zero-TTL expiration regression: consecutive monotonic timestamps can be equal at Windows timer resolution. The mediator used `elapsed > TTL`, leaving an equal-deadline session live. Corrected to `elapsed >= TTL`; no sleep, skip or reduced expectation was added. Redacted Check annotations made the exact assertion accessible despite blocked artifact hosts. Also normalized the child environment allowlist to uppercase for Windows environment-key casing without expanding which variables are allowed. Subsequent completed CI outcomes are recorded in CI_EVIDENCE.md.
