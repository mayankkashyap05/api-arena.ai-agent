# Clean-archive verification

Archive: `arena-phase4a-gateway-lab.zip` (130 files, 174 KB before this doc)
SHA-256: recorded in `SHA256SUMS` next to the archive (the archive cannot contain its own
final hash; doing so would change the hash).
(also recorded in the project's `SHA256SUMS`).

## Procedure actually run

1. `unzip -q arena-phase4a-gateway-lab.zip -d /tmp/clean-extract` (fresh directory, no repo).
2. `cd /tmp/clean-extract && python3 scripts/run-tests.py --groups A --repeat 1`
   → **117 tests, 0 failures, 0 errors, 0 skipped, 0 flaky**. Core suite needs **no pip
   packages** — stdlib only.
3. Simulated a truly clean environment (blocked `anthropic`, `openai`, `mcp` imports):
   SDK and MCP-SDK tests **skip with explicit reasons** (`SKIP: … pip package not
   installed`), never silently pass. Group C reports the Node gate as BLOCKED.

## What the archive excludes (verified by listing)

`.git/`, `__pycache__/`, `*.pyc`, `state/` (tokens/PID/logs), `reports/tmp/`, `*.log`,
`node_modules/`, virtualenv directories. No credentials are present in the archive.

## Environment of this verification

Linux (Arena sandbox), Python 3.13.18, Node 20.20.2, no Windows host.
Windows scripts are inside the archive but **unexecuted here** (see acceptance report F).
