# Phase 4A — security assessment

Scope: the Python gateway, its HTTP surface, the fixture MCP server, and the Windows
package. Out of scope: any real provider, any real credential, any external service.

## Threat model

| Threat | Control | Evidence |
|---|---|---|
| Remote access to the gateway | Loopback bind enforced; non-loopback rejected at startup | `security.py::test_non_loopback_bind_refused` |
| Credential theft via process list | Tokens from env or 0600 file; `--token` documented as test-only; PS scripts never pass tokens in argv | `security.py::TokenHandling`, `portability.py::test_start_script_…` |
| Credential leakage in logs | Request-line logging only; redaction of `Bearer`/`x-api-key` values and known secrets | `security.py::SanitizedLogging` (3 tests) |
| Admin surface abuse | Separate admin credential; admin routes 404 when unconfigured; user token cannot reach them | `http_hardening.py::test_user_token_cannot_reach_admin_routes` |
| Request smuggling | Reject `Transfer-Encoding`, duplicate/conflicting/non-numeric `Content-Length` | `http_hardening.py` (4 tests) |
| Memory exhaustion | Body 1 MiB cap with bounded drain; tool args 64 KiB; result 1 MiB; queue 64; session/call caps; turn retention | `http_hardening.py`, `lab_profile.py` (huge args) |
| Thread exhaustion | Bounded semaphore, 503 for excess, recovery verified | `http_hardening.py::test_thread_cap_enforced` |
| Slow-loris bodies | Real body deadline → 408 and connection close | `http_hardening.py::test_slow_body_terminated_by_timeout` |
| Arbitrary code execution | No shell/eval/exec anywhere in the gateway package; MCP fixture exposes one read-only tool | `security.py::NoExecutionSurface`, `mcp_interop.py::test_no_shell_tool_exposed` |
| Data exfiltration | No outbound network capability in the gateway; CLI runs used a `socket.connect` blocker; harness audit hook records non-loopback connects | `security.py::test_no_network_client_capability_in_gateway` |
| Cross-session probing | Cross-session result → `unknown_call_id`, owner record untouched | `lab_profile.py::test_cross_session_result_rejected_without_leaking_existence` |
| Unvalidated tool execution | Gate: no tool block before schema validation; withheld calls never actionable | `lab_profile.py::GatedStreaming` |
| Accidental system-wide changes (Windows) | Scripts contain no `Set-ExecutionPolicy`, no firewall rules; static assertions | `portability.py::test_ps_scripts_do_not_change_execution_policy_or_firewall` |

## Residual risks

1. **Stateless bucket ambiguity** — two header-less clients reusing the same call id could
   collide. Mitigated by upstream-generated unique ids; documented.
2. **Token on disk** — 0600/ACL-owner-only, but any process running as the same user can
   read it. Inherent to single-user local tooling.
3. **Windows scripts unexecuted** — static checks only; real behaviour on Windows is
   NOT_TESTED. `TEST-GATEWAY.ps1` is the gate.
4. **Claude Code CLI permission model** — untouched by design. The gateway cannot enforce
   client-side approvals; it only refuses to invent tool calls.

## What this assessment does not claim

No claim is made about any production deployment, multi-user host, or real provider
integration. The gateway is a test lab that binds loopback and speaks mock replies.
