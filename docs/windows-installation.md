# Windows gateway lab

Use Windows PowerShell 5.1 or PowerShell 7 and Python 3.11 or newer. The gateway runtime uses the Python standard library. Use a disposable local copy outside synced folders when generating credentials.

From the project root, run the supported scripts in the order shown.

```powershell
powershell.exe -NoProfile -File .\windows\START-GATEWAY.ps1
powershell.exe -NoProfile -File .\windows\STATUS-GATEWAY.ps1
powershell.exe -NoProfile -File .\windows\TEST-GATEWAY.ps1
powershell.exe -NoProfile -File .\windows\RESTART-GATEWAY.ps1
powershell.exe -NoProfile -File .\windows\STOP-GATEWAY.ps1
```

The launcher probes loopback ports from the requested port through the next 30. Use its printed base URL and the persisted port in `state/gateway.port`. Its readiness marker means the process bound a socket. Run the smoke test to verify that clients can actually connect.

Pass the same `-StateDirectory` to START, TEST and STOP to keep PID records, tokens and logs in a dedicated directory outside the source tree. For example, use `(Join-Path $env:LOCALAPPDATA 'ArenaGatewayLab')` in ordinary PowerShell after the ACL diagnostic succeeds. Omitting the option uses the project-local `state` directory.

The launcher creates separate client and administrative token files after verifying protected Windows access rules. It reuses valid files and rotates both when started with `-NewToken`. Replace the stored client credential after rotation. Keep both values private.

The stop script checks the recorded PID, creation time, executable, and instance marker, then requests shutdown through that instance's control directory. If identity is ambiguous, it reports the process record and exits. For a legacy launcher that is still running, stop it from its original terminal before using the new scripts.

For the grouped tests, use:

```powershell
python scripts/run-tests.py --groups AF --repeat 1 --out reports/phase4b/local-validation
```

See [Phase 4B status](../reports/phase4b/PROJECT_STATUS.md) for observed Windows results. The upstream is the deterministic mock.
