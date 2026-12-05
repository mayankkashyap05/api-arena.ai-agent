# Current engineering status

**ARENA_UPSTREAM_BLOCKED** — no live Arena adapter or reasoning. Mock/lab IDs are fixtures, not provider models.

## V11 Windows acceptance (2026-12-05)

The actual merged local revision is `b695d41c932d359d78f9369cf33c21a2e6b411d5`, a merge commit with the reported PR head as its second parent. Local `origin/main` points to this revision; live remote references could not be checked because DNS/network access was unavailable. The working tree was clean before acceptance; current phase11 evidence is untracked pending review.

On the installed Windows 11 Pro build 26300 with Python 3.13.3, PowerShell 7.6.10, Git 2.49.0, Node 26.13.1, Claude Code 2.1.335, and Claude Desktop 18.35363.2.0, Groups B (18) and E (1) passed. Group A was run twice: each 200-test run had 199 passes and one error in the token-file ACL test because its child Windows PowerShell could not load `Microsoft.PowerShell.Security`; Group F collected four lifecycle tests and failed because child PowerShell rejected unsigned scripts under execution policy, with one cleanup error. Group C was not run because the pinned API Anything checkout is absent locally. The actual CLI rejected the offered fixture model; no tool acceptance occurred.

The existing protected runtime state was reused. Worker mode started at `127.0.0.1:8788`; smoke passed 6/6. Authenticated health and CIM confirmed a distinct worker child process and explicit owned-fixture identity, with `actual_reasoning=false`; the offered models are `mock-claude-model` and `lab-mock-claude`. After testing, the gateway was restarted with the same state and tracing disabled; token file timestamps were unchanged. Desktop native Read/Write/Edit, independent Reads, permission denial and one MCP audit result were observed, but full worker result correlation/continuation is still unresolved. MCP acceptance is partial because the lifecycle trace has two distinct issued IDs; no second audit side effect was observed. API Anything is blocked by the absent pinned checkout. Session isolation and replay remain untested. Trace rotation passed an isolated concurrent probe. Cancellation invalidated the shared worker; late-result rejection was not independently tested. No credentials were rotated and no source fix was made. See [phase11 evidence](../reports/phase11/WINDOWS_ACCEPTANCE.md).

Phase 9 work preserves stdlib Python, audits the vendored bridge, fixes a reproduced replay-dispatch path, adds an opt-in typed-event contract qualifier, and improves CI/release evidence. No bridge runtime components were imported. See [phase9 evidence](../reports/phase9/FINAL_PRODUCTION_READINESS.md) and [reuse ADR](../reports/phase9/ARCHITECTURE_DECISION.md).

Supported protocols are subsets, verified with owned fixtures and official SDK clients. A successful fixture result does not prove Windows native-client or real-provider acceptance. Historical CC-09 has two actual MCP executions; the reproduced dispatch defect is not a proven historical root cause.

## Safe Windows operation

Python 3.11+; no runtime pip install or Node required. Use a reviewed checkout outside synced folders. Preserve private state/token files. Do not lower execution policy. Review downloaded scripts and use your organization's trusted-script approval procedure (Unblock-File only for files you inspected and trust); managed restrictions require administrator approval.

```powershell
$state = Join-Path $env:LOCALAPPDATA 'ArenaGateway-Phase9'
.\windows\START-GATEWAY.ps1 -StateDirectory $state -Port 8788 -Upstream lab -TraceLifecycle
.\windows\TEST-GATEWAY.ps1 -StateDirectory $state
.\windows\STOP-GATEWAY.ps1 -StateDirectory $state
```

Startup chooses an available loopback port and prints the effective URL and token paths. Never terminate an unrelated listener. Restart means stop then start with the same StateDirectory. Do not use `-NewToken` except intentional rotation while stopped. State is protected, outside Git; pending tool state is volatile and cannot be resumed after restart. Do not repeat uncertain side effects automatically.

Desktop: use Gateway / Static API key / Bearer, printed effective base URL and private **client** token (never admin token). Discover the offered fixture model rather than guessing a real model identity. See [Desktop guide](../windows/guides/claude-desktop.md) and [CLI guide](../windows/guides/claude-code-cli.md). Preserve existing configuration for rollback. No normal permission prompts may be bypassed.

Configuration source of truth remains [example env](../config/example-config.env), `src/gateway/config.py` and existing launcher parameters; no parallel Node configuration was introduced. Protocol and security limitations remain in [supported features](supported-features.md), [security assessment](../reports/phase9/SECURITY_ASSESSMENT.md) and [upstream contract results](../reports/phase9/UPSTREAM_CONTRACT_RESULTS.md).

## V10 transport increment

`worker` is now a selectable **owned contract subprocess**, not an Arena model. See [implemented transport and limits](WORKER_TRANSPORT.md). All three HTTP surfaces mediate real pipe traffic, structured calls and correlated fresh client results. Runtime dependencies remain stdlib-only.

For routine updates reuse your existing protected StateDirectory; stop first and preserve its credentials. To test the worker, change only `-Upstream lab` to `-Upstream worker` in the commands above. The child starts on the first inference; `/health` reports its PID/state. Cancellation is process-scoped and requires deliberate stop/start before further worker use. Do not retry uncertain operations on restart.

Tracing now rotates at 1 MiB with two backups by default. Optional `GATEWAY_TRACE_MAX_BYTES` (512–67108864) and `GATEWAY_TRACE_BACKUPS` (0–8) set bounds. Trace failure disables tracing without breaking inference. Unix trace directories must be private; Windows trace files receive/verify owner-only DACLs. No raw runtime trace is committed.
