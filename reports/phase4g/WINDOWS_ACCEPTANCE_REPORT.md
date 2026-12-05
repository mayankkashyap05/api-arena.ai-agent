# Phase 4G Windows Acceptance Report

Status: **IN PROGRESS**. Updated 2026-12-05. This report separates current
local observations from historical evidence and source-only inspection.

## Merged revision

- Local root: `C:\Users\kashy\OneDrive\Documents\api-arena.ai-agent`
- Branch: `main`; `HEAD` and local `origin/main`: `08368e42c57d8da6df85cbfc79fac15a0702e75d`
- Merge parents: `baaa7dce109108683351cf3046a71e3eb93ba077` and
  `89f848cba2c1f6f7d6f49112f885cde26dee0339`.
- The Arena changes, including `e973787`, are ancestors of `HEAD`.
- Initial working tree was clean. No source files have been changed. GitHub
  could not be reached from this shell to refresh remote refs.

The old handover's Arena working-branch description is historical. This local
checkout is the merged `main` branch. The handover's 187 passing tests are also
historical Linux results, not current Windows results.

## Current Windows observations

- Windows `10.0.26300.9974`; PowerShell `7.6.9`; Python `3.13.3` at
  `C:\Python313\python.exe`; Node `v26.13.1`; npm `11.17.0`; Git
  `2.49.0.windows.1`; Claude Code CLI `2.1.335`.
- No project virtual environment exists. Anthropic SDK is not installed in the
  active Python; OpenAI and MCP SDK imports are available there.
- Claude Desktop is installed and running. Its version was not independently
  established. A prior CC-09 session is visible in the UI, dated about nine
  hours before inspection; it ended with a `Blocked` fixture card and a CC-01
  reply. That is historical UI evidence, not a new invocation.
- No gateway listener is present on port `8787`. The historical state directory
  `%LOCALAPPDATA%\ArenaGateway-Phase4C` is absent. The current launcher defaults
  to `<repo>\state` unless `-StateDirectory` is supplied. No token values were
  inspected.
- The Codex shell cannot connect to a socket it just bound (`WinError 10013`).
  Its disposable ACL probe did not confirm a protected user-only file. A small
  owned subprocess did start and exit successfully. The local socket/ACL suites
  therefore require ordinary PowerShell.

## Source review

The merged source contains the requested fixes: distinct native Write and Edit
classification; CC-14 call-ID correlation and complete results; CC-08's
accepted-result-derived selector (`answer` or `zero`) and chain aggregation;
exact MCP tool selection; registration of native-tool contracts in Group A;
the pinned API Anything Group C fixture integration; sanitized fixture audit;
and CI checks that enforce minimum counts and zero skips.

Group D is not an executable runner group: `run-tests.py` marks it `EXTERNAL`
and points to a separate results file. Group F has three Windows lifecycle
tests. The test module hardcodes `-ExecutionPolicy Bypass`; the requested
ordinary PowerShell run instead overrides only that invocation to
`powershell.exe -NoProfile`, leaving test logic unchanged and respecting the
project's no-bypass restriction.

The API Anything Desktop path can use the current exact-name CC-10 fixture
scenario with a project-scoped tool schema. Acceptance must use a dedicated
`API_ANYTHING_HOME`, `--sites local-fixture --no-learn`, and the owned loopback
fixture. The existing broad Desktop API Anything connector will not be invoked.

## Test status

No post-merge suite has run yet in this restricted shell. The ordinary
PowerShell batch is in `run_windows_test_batch.ps1`; it runs Group A twice,
Groups B/C/E, and the three Group F lifecycle tests without a policy-bypass
flag. Group C requires the pinned checkout and built `dist/cli.js`; the batch
verifies both before accepting a result.

## Native test preparation

Fresh workspaces with random fixtures are under `reports/phase4g/workspaces/`.
Fixture digests, targets and the project-owned MCP configuration are recorded
in `DISPOSABLE_WORKSPACES.json`. No tool has been invoked from the gateway.

Actual post-merge Claude Code and Claude Desktop tests, the controlled gateway
restart, MCP execution, API Anything Desktop execution, cancellation, replay,
session isolation, and live trace inspection remain **NOT_TESTED**. No
Arena endpoint or inference service was contacted; `ARENA_UPSTREAM_BLOCKED`
remains in force.
