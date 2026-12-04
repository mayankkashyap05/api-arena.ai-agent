# Windows execution context diagnosis

The controlled comparison reproduced both failures in Codex and passed outside Codex as the same Windows user. The Codex parent Python process and its child had `TokenIsAppContainer=true` and were non-elevated. The ordinary PowerShell Python process reported `TokenIsAppContainer=false` and was also non-elevated. The current-user SID matched across contexts.

| Probe | Codex workspace-write | Ordinary non-admin PowerShell |
|---|---|---|
| Socket create, bind and listen on an ephemeral IPv4 loopback port | Passed | Passed |
| Same-process Python, child Python and separate .NET PowerShell client | All returned WinError 10013 | Each received `arena-loopback-ok` |
| curl.exe and Invoke-RestMethod with direct loopback URLs | Both failed to connect | Both received `arena-loopback-ok` |
| Listener ownership and cleanup | Owning process held the socket and could rebind after close. OS listener query denied by CIM. | OS listener query matched the Python PID. Cleanup and rebind passed. |
| Dummy ACL in project and TEMP | The Win32 and .NET setters returned success, but the ACL stayed inherited and the owner-only check rejected it | Both setters produced protected, owner-only ACLs |
| Dummy ACL under LOCALAPPDATA | Outside the managed writable paths | Passed |
| One-command approval | The approval policy rejected the loopback-only request before execution | Ordinary run was supplied by the user |

The first ordinary run resolved Python to `C:\ProgramData\anaconda3\python.exe`. Codex used `C:\Python313\python.exe`. A second ordinary run used the exact Codex Python executable and passed loopback and LOCALAPPDATA ACL checks. The PowerShell and curl controls also reproduced the split independently. Both Win32 and PowerShell/.NET ACL checks reproduced the ACL split. [Same-interpreter preflight](ordinary-validation/same-python-preflight.json)

The comparison isolates the failures to Codex's AppContainer execution context on this machine. Which Windows filtering rule enforced the TCP denial was not inspected. No additional host-wide firewall investigation was warranted once ordinary PowerShell passed. The current Codex permission profile restricts network access, and its granular approval policy disallows shell escalation. No sandbox policy, ACL outside the disposable fixtures, or global Windows security setting was changed. [Codex Windows sandbox](https://developers.openai.com/codex/windows) · [Codex approvals and security](https://developers.openai.com/codex/agent-approvals-security) · [Microsoft AppContainer isolation](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation)

## Reproduction

```powershell
python scripts/phase4b-windows-diagnostics.py --context codex --output reports/phase4b/EXECUTION_CONTEXT_CODEX_RECHECK.json
```

```powershell
python scripts/phase4b-windows-diagnostics.py --context ordinary --localappdata --output reports/phase4b/EXECUTION_CONTEXT_ORDINARY.json
```

[Per-client commands, timing and responses](LOOPBACK_DIAGNOSTICS.json) · [Windows DACL evidence](WINDOWS_ACL_DIAGNOSTICS.json)
