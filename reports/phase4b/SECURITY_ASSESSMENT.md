# Phase 4B security assessment

The foreground process bound only to a loopback address and the runtime's explicit selectable upstreams are `lab`, `mock` and `none`. Source tests for gateway-side shell execution and outbound HTTP client references passed. The disposable foreground probe also enabled a process-scoped Python audit hook for non-loopback connects. Its inbound HTTP client could not connect, so the probe provides startup and shutdown evidence only.

The packaged launcher refused to write a token when Windows reported an inherited DACL. The client and administrative tokens are stored separately, and a successfully launched instance should be tested for credential separation, rotation and reuse under an ordinary local Windows execution context. Use an unsynced disposable folder for credential files. Startup uses an exclusive loopback bind, while shutdown verifies process identity and lets that instance exit through its own cleanup path.

Tool results are scoped to the credential, protocol and model. An explicit session is also enforced when supplied. Headerless Anthropic additionally requires evidence in the preceding transcript. Clients with the same credential and an identical copied transcript are indistinguishable, and the in-memory store does not restore pending calls after restart. Headerless OpenAI clients with a shared credential still rely on opaque call IDs for correlation. Multi-client production readiness remains open.

Claude Code ran with a generated disposable credential, a private test profile, and nonessential traffic suppression. A native client may not honor a Node preload. Claude Desktop networking was not exercised. Dependency installation and API Anything execution were not part of these probes. Official documentation research and Codex networking are separate activities. No excluded inference endpoint was requested and no system-wide network or TLS configuration was changed.

## Execution-context recovery

PowerShell, curl and Python failed loopback in the Codex AppContainer and passed as the same user in ordinary PowerShell. Both dummy ACL implementations verified owner-only protection in ordinary Windows. The packaged script can now select unsynced state with `-StateDirectory`, and the smoke script validates the persisted port and disallows redirects. No machine-wide firewall, endpoint protection, Windows ACL policy, or Codex permissions were changed.
