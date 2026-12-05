# Current Project Status — Phase 4G

**Status: IN PROGRESS — downstream infrastructure is not yet accepted.**

The merged revision is present locally at `08368e42c57d8da6df85cbfc79fac15a0702e75d`
on clean `main`. Arena changes are included. Current source review confirms
the native-tool, continuation, MCP, API Anything fixture and CI improvements.

## Evidence by layer

| Layer | Current state |
|---|---|
| Mock gateway source | VERIFIED_SOURCE; no source changes made |
| Windows core and SDK suites | NOT_TESTED on this machine; ordinary PowerShell batch requested |
| Windows lifecycle suite | NOT_TESTED; test invocation will omit the unsafe policy-bypass flag |
| API Anything CLI/MCP fixtures | NOT_TESTED on Windows; pinned checkout absent |
| Claude Code CLI | Installed, version 2.1.335; post-merge gateway integration NOT_TESTED |
| Claude Desktop | Installed and running; current gateway not listening; post-merge connectivity NOT_TESTED |
| Native Read/Write/Edit | Workspaces prepared; new Desktop execution NOT_TESTED |
| Native MCP | Historical Desktop block remains; new execution NOT_TESTED |
| API Anything Desktop MCP | CC-10 can address an exact project-scoped tool; end-to-end execution NOT_TESTED |
| Tracing/security | Source says optional and sanitized; no current runtime trace to audit |
| Arena reasoning transport | **ARENA_UPSTREAM_BLOCKED** |
| Arena-powered Desktop | BLOCKED pending authorized reasoning transport |

## Immediate blockers

1. Socket and DACL operations are denied in the Codex shell. User-run test
   results are required from ordinary PowerShell.
2. `%LOCALAPPDATA%\ArenaGateway-Phase4C` is absent and port `8787` has no
   listener. The existing Desktop credential cannot be matched to a gateway
   token without the original state. Do not create replacement credentials or
   alter the Desktop provider profile until the original state is located or
   the user explicitly authorizes a replacement.
3. Claude Desktop is open to an old CC-09 conversation showing a Blocked card.
   A fresh trusted workspace and normal client approvals are still required.
4. The current shell cannot refresh GitHub remote refs due to DNS/network
   failure; local `main` and `origin/main` are at the same merge SHA.

No claim is made that GitHub CI, historical Windows reports, or a local
contract test proves actual Desktop execution. The final readiness decision
will be updated after the requested Windows and client evidence is collected.
