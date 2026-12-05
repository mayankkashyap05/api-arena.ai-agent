# Current engineering status

**ARENA_UPSTREAM_BLOCKED** — no live Arena adapter or reasoning. Mock/lab IDs are fixtures, not provider models.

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
