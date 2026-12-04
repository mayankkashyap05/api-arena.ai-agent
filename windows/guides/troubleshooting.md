# Troubleshooting

## "Port … is busy"
The start script automatically tries the next 30 ports and prints the one it chose.
It never kills another process. To see who owns a port:
`Get-NetTCPConnection -LocalPort 8787 | Select-Object OwningProcess`

## "Gateway already running (PID n)"
`state\gateway.pid` points at a live python process whose command line mentions
`gateway`. Run `STOP-GATEWAY.ps1`, or delete the PID file after confirming no gateway
process exists (`Get-Process python`).

## "Python 3.11+ not found on PATH"
Install Python from python.org (or the Store) and re-open PowerShell. The gateway is
stdlib-only; no pip packages are required for the core.

## 401 from every request
Use the token **file** contents exactly, with no trailing newline issues:
`(Get-Content .\state\gateway-token.txt -Raw).Trim()`.
The admin routes need `state\gateway-admin-token.txt`, a different credential.

## `icacls` warning during start
The token file ACL could not be restricted. Move the folder out of a synced/preloaded
location (OneDrive etc.) and retry; the gateway still works but the file may be readable
by other local accounts.

## "script cannot be loaded because running scripts is disabled"
Invoke with a per-process bypass (`-ExecutionPolicy Bypass` on the command line only).
This package never changes the machine-wide policy.
