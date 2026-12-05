# Owned provider contract

`src/gateway/upstream/base.py` remains provider-independent. `contract.py` adds opt-in typed-event qualification with start/terminal ordering, call identity, declared-tool membership, object arguments, cooperative deadline and iterator cleanup. `tests/phase4a/upstream_contract.py` uses only project-owned in-process fixtures. Four test methods pass; malformed cases use subtests, not inflated counts. An initial test constructor typo failed two tests and was corrected before the full regression run.

No separate worker was justified. Thus worker handshake/reconnect/termination are NOT implemented or claimed. Capability discovery uses adapter.describe; creation/closure remains Store runtime ownership. Text, structured calls, multiple calls, correlated results, dependencies, cancellation and isolation are exercised by the existing core/SDK suites. The new qualifier does not enforce argument schemas (Registry/GatedToolStream do), interrupt blocking provider code, or mediate production traffic. A real transport still requires bounded interruptible reads, capability negotiation and provider session ownership. No speculative Arena adapter exists.

## V10 supersession

The above describes V9 only. A real private-stdio worker and HTTP mediator now exist. See docs/WORKER_TRANSPORT.md, V10_TRANSPORT_RESULTS.md and V10_REGRESSION_RESULTS.json. The qualifier validates decoded worker traffic; it is not counted as the IPC implementation.
