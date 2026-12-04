# Remaining Phase 4B blockers

| Status | Item | Observation and closure |
|---|---|---|
| BLOCKED | Loopback HTTP | Same-process raw connects and direct HTTP to a verified listener returned WinError 10013. A Windows execution context must support client connections to 127.0.0.1 before HTTP and SSE integration can finish. |
| BLOCKED | Secure persistent token creation | Owner-only DACL changes returned success but subsequent reads showed inherited ACLs inside this sandbox. Recheck on ordinary local NTFS using the packaged start and independent Get-Acl test. |
| BLOCKED | Claude Code 2.1.335 inference | Two disposable client runs emitted an unrecognized mock-model diagnostic and did not complete. Gateway logs contain no requests. Retry after HTTP succeeds and check the actual wire model ID. |
| PARTIAL | Claude Code MCP | The native CLI listed the project fixture as pending approval. Approve only the disposable stdio fixture interactively when the inference test can run. |
| NOT_TESTED | Claude Desktop Code tab | Claude is registered in Start. AppX version enumeration was denied. Runtime test requires a healthy mock gateway and the installed Desktop client's developer form. |
| BLOCKED | Official MCP SDK | SDK 1.27.0 child stalled even though direct stdio passed. The host's Python socket-pair probe also stalled. Retry in a local environment with working loopback sockets. |
| NOT_TESTED | API Anything | Node satisfies the requirement, but no compatible checkout was discovered and the experiment is optional. |
| BLOCKED | ARENA_UPSTREAM_BLOCKED | Arena's public Agent Mode help material documents hosted tools and sandbox execution. The public material reviewed did not establish the required authorized external tool and continuation interface. [Arena Agent Mode](https://help.arena.ai/articles/5432423882-how-to-use-agent-mode) |

## Execution-context recovery

Ordinary Windows resolves the TCP and protected-DACL environment blockers. Codex itself remains constrained by AppContainer, so it can inspect report files but depends on ordinary PowerShell for these gated tests. The first ordinary launch recorded successful protected-token preparation and cleanup. Its capture-file handling was corrected before requesting a separate retry. Native tool permissions, CLI MCP invocation and Desktop behavior still require direct evidence.

## Verified ordinary recovery and remaining gaps

Authenticated mock HTTP and SSE, local token rotation, CLI inference, native Read and the official MCP SDK work in ordinary Windows. Remaining gaps include the intermittent overload response regression, interactive CLI MCP, native file creation and denial, and Claude Desktop. Codex's AppContainer remains unable to connect to localhost or verify protected ACL changes.

After the second overload fix, three focused runs passed. The complete portable suite on the final source, client-side MCP approval and invocation, native Write and denial, and Desktop remain separate gates. [Targeted overload and CLI MCP evidence](CLI_MCP_INTERACTIVE.json)
