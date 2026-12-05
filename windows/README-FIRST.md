# Windows gateway lab

The gateway listens on loopback and responds with the deterministic `claude-code-lab` fixture. Use Python 3.11 or newer and a disposable project copy outside synced folders.

```powershell
powershell.exe -NoProfile -File .\windows\START-GATEWAY.ps1
powershell.exe -NoProfile -File .\windows\STATUS-GATEWAY.ps1
powershell.exe -NoProfile -File .\windows\TEST-GATEWAY.ps1
powershell.exe -NoProfile -File .\windows\RESTART-GATEWAY.ps1
powershell.exe -NoProfile -File .\windows\STOP-GATEWAY.ps1
```

Start prints the base URL and credential file paths. It tries the next loopback port if the requested one is unavailable. Wait for the smoke test to pass before configuring a client. Stop checks process identity and requests graceful shutdown.

Run `START-GATEWAY.ps1 -NewToken` to rotate both credentials while the gateway is stopped. Insecure existing files or a filesystem that cannot enforce protected ACLs cause startup to stop before it uses those files.

See the [Windows procedures](../docs/windows-installation.md), [Claude Code instructions](guides/claude-code-cli.md), [Claude Desktop instructions](guides/claude-desktop.md), and [Phase 4B evidence](../reports/phase4b/PROJECT_STATUS.md).

Review downloaded scripts first. If Windows blocks downloaded files, use the documented trusted-script review/unblocking procedure; do not lower machine or process execution policy. Managed policy restrictions require administrator approval.
