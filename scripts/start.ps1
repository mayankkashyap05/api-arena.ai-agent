# Compatibility wrapper (Phase 4A): the supported Windows entry point is
# windows\START-GATEWAY.ps1, which generates its token into an owner-only file
# (never argv), selects a free port, and writes a verified PID file.
& (Join-Path $PSScriptRoot "..\windows\START-GATEWAY.ps1") @args
