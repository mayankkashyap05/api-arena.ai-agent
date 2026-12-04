# Legacy Phase 3 tests (SUPERSEDED — not executed)

These modules target the **Phase 3 gateway API**, which Phase 4A replaced:

| Phase 3 API | Phase 4A replacement |
|---|---|
| `Store.submit_result(...) -> ToolCall` | `-> (call, replayed)` — replay-aware |
| session required for correlation | documented `x-claude-code-session-id` or stateless bucket |
| scenario chosen by `_scenario`/header only | `lab` profile from client-declared tool registry |
| tool blocks streamed before validation | `GatedToolStream` gates on completion |
| per-path cancel helpers | single `Gateway.cancel_turn()` primitive |

They are **kept for the record** (the original files are also in git tag
`phase3-baseline`) and are **not** part of the executed suite. Every behaviour
they covered is re-asserted in `tests/phase4a/*`:

* `test_auth_routing`      → `phase4a/security.py`, `phase4a/http_hardening.py`
* `test_anthropic`         → `phase4a/protocols.py`
* `test_openai`            → `phase4a/protocols.py`
* `test_schema_state`      → `phase4a/lab_profile.py` (idempotency), `phase4a/sessions.py`
* `test_security_network`  → `phase4a/security.py`, `phase4a/http_hardening.py`
* `test_mcp_sdk`           → `phase4a/mcp_interop.py` (group E) + SDK conformance below
* `test_streaming_evidence`→ `phase4a/lab_profile.py` (GatedStreaming), evidence run script
* `test_api_anything_static` → `phase4a/api_anything.py` (group C, dynamic discovery)

Nothing was deleted to raise a pass rate; these files fail only because the API
they call no longer exists.
