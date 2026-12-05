# Phase 4G Compatibility Matrix

`VERIFIED_SOURCE` means reviewed in the merged local tree; it does not imply
runtime acceptance. `HISTORICAL` identifies prior evidence that is retained
without being relabeled as a current test.

| Capability | Source | Current Windows runtime | Current native client | Evidence/status |
|---|---|---|---|---|
| Gateway core | VERIFIED_SOURCE | NOT_TESTED post-merge | NOT_TESTED post-merge | `WINDOWS_ACCEPTANCE_REPORT.md` |
| Group A core suite | Registered; CI minimum 169 | Pending ordinary PowerShell | Not applicable | Historical Linux/GitHub Windows CI only |
| SDK conformance B/E | Registered; CI minimums B=9/E=1 | Pending ordinary PowerShell | Not applicable | Historical Linux only |
| API Anything CLI/MCP C | Pinned fixture suite, 8 tests | Pending checkout/build and ordinary PowerShell | Not applicable | Historical Linux only |
| Windows lifecycle F | Three tests | Pending safe no-bypass invocation | Not applicable | Current shell restricted |
| Claude Code CLI | Installed v2.1.335 | Version verified; integration pending | NOT_TESTED post-merge | Phase 4B results are historical |
| Claude Desktop connectivity | Loopback and auth source reviewed | No listener on 8787 | NOT_TESTED post-merge | Existing profile left unchanged |
| Native Read / Write | Correct source scenarios | Workspaces prepared | NOT_TESTED post-merge | Prior Phase 4C result is historical |
| Native Edit | CC-13 source contract | Workspaces prepared | NOT_TESTED | Requires native Edit identity and file hashes |
| Multiple Read / sequential | CC-14 and CC-08 source contracts | Workspaces prepared | NOT_TESTED | Requires correlated lifecycle trace |
| Permission denial | CC-06 result path in source | Not run | Historical partial stop only | Explicit denial vs cancellation unresolved |
| Project MCP fixture | Stable identity and sanitized audit | Fresh config prepared | Historical Desktop Blocked | New invocation pending |
| API Anything native MCP | CC-10 supports scoped per-operation fixture tool | Local fixture checkout pending | NOT_TESTED | Exact schema and tool name must be observed |
| Cancellation / replay / isolation | Source contracts exist | Not run | NOT_TESTED post-merge | Separate fresh sessions/workspaces prepared |
| Sanitized tracing | Optional allowlist in source | No trace active | NOT_TESTED | Runtime privacy audit pending |
| Arena Agent Mode reasoning | `ARENA_UPSTREAM_BLOCKED` | BLOCKED | BLOCKED | No supported authorized transport established |
| Arena-powered Claude Desktop | No adapter | BLOCKED | BLOCKED | Cannot pass while upstream gate is blocked |
