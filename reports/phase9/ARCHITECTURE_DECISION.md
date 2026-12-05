# ADR: preserve Python; no bridge runtime integration

Decision: Strategy A + E. Retain stdlib Python gateway and typed internal event transport; no Node worker. A small independent contract qualification helper exercises provider lifecycle without platform wire assumptions.

A preserves tested protocols, Windows operations, schema gating and correlation with zero runtime dependencies. B adds IPC, process supervision, credentials attack surface and Windows deployment cost with no authorized provider benefit. C offers no measured gain: TTL/JSON/schema utilities already exist. D loses working behavior while importing browser/Node dependencies. E is therefore the bridge decision. Licensing remains unchanged and upgrade risk isolated. No latency benchmark justifies any alternate strategy.

State stays volatile. Do not persist raw messages/results or restore uncertain pending operations after restart. Native client histories are not gateway database backups. Unknown results fail explicitly; user must resolve uncertain side effects, not auto-retry. SQLite is not introduced without a safe resume contract.
