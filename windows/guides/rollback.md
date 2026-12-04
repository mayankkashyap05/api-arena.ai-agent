# Rollback / clean removal

1. Stop the gateway: `.\windows\STOP-GATEWAY.ps1`
2. Remove local state (token files, PID, logs): `Remove-Item -Recurse -Force .\state`
3. If you registered the fixture MCP server, delete its entry from
   `claude_desktop_config.json` / `.mcp.json`.
4. Delete the extracted folder. Nothing was installed system-wide; no registry keys,
   firewall rules, or execution-policy settings were changed.
5. If you set `ANTHROPIC_BASE_URL` / `ANTHROPIC_AUTH_TOKEN` in a shell, remove them:
   `Remove-Item Env:ANTHROPIC_BASE_URL, Env:ANTHROPIC_AUTH_TOKEN`
