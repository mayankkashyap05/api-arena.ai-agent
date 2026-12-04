# Phase 4A — remaining blockers and open items

Nothing here is folded into a pass count. Each entry names what would close it.

| # | Item | Status | Why | Closure |
|---|---|---|---|---|
| 1 | Windows scripts executed on a real Windows host | **NOT_TESTED** | No Windows machine in the build environment | Run START → TEST → STOP on Windows 11; replace static-only evidence |
| 2 | Claude Desktop integration | **NOT_TESTED** | No Desktop client available | Follow `windows/guides/claude-desktop.md`; capture a session with `fixture_value` |
| 3 | Claude Code CLI: MCP invocation through the CLI | **NOT_TESTED** | No MCP server configured in the CLI run | Add `.mcp.json`, then re-run item 7 of the CLI harness |
| 4 | Claude Code CLI: `count_tokens`, long-stream heartbeat survival | **NOT_TESTED** | Not observed in time-boxed runs | Longer session; endpoint already verified via HTTP |
| 5 | API Anything runtime | **BLOCKED** | Sandbox Node 20.20.2 < required `>=22.13.0`; no bypass attempted | Provide Node ≥ 22.13.0, then run group C execution test |
| 6 | Any live provider integration | **BLOCKED** | No authorized interface; agent must not contact the provider | User decision + documented public interface for tool-result lifecycles |
| 7 | Real-model behaviour (reasoning, caching, thinking) | **NOT_APPLICABLE** | This is a mock; claiming these would be fabrication | Out of scope by design |
| 8 | Group C execution test | **NOT_TESTED** | Node gate blocks it | Same as #5 |

## Known limitations (documented, not blockers)

* Stateless correlation can mis-attribute if two header-less clients reuse identical call
  ids concurrently. Upstream-generated ids are unique per turn in practice.
* Replay detection is payload-hash based: whitespace-different but semantically equal
  results count as conflicts.
* Gated tool streaming adds up to one buffer window of latency before a tool block appears.
* Cancellation cannot undo side effects the client already performed.

## Deliberately not done

* No fallback to any external provider, no undocumented endpoints, no credential or
  browser-session inspection, no remote execution surface, no system-wide Windows changes.
