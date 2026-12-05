# CI evidence — GitHub Actions runs (2026-12-04)

Workflow: `.github/workflows/ci.yml` · Repo: `mayankkashyap05/api-arena.ai-agent`
Branch: `arena/3066ceb0-api-arena-ai-agent` · PR: #1

## Runs

| Run | Commit | Trigger | Result |
|---|---|---|---|
| 47436239263 | `d224f44` | pull_request | success — all 4 jobs (pre-verify-step version) |
| 47436569009 | `d093fcf` | pull_request | success — all 4 jobs **with** `ci-verify` (PASS + 0 failures + 0 skips enforced) |
| 47436866359 | `e973787` | pull_request | success — all 4 jobs with `ci-verify` **and** per-platform minimum counts + Group E in CI |

## What each green job proves (and how)

Every test job ends with `scripts/ci-verify.py --no-skips --min-tests ...`,
which fails the job unless the group is `PASS` with 0 failures, **0 skips**,
and at least the baseline test count. Therefore job success ⇒ the assertions
held on that runner:

| Job | Runner OS | Groups | Enforced minimums | Proves |
|---|---|---|---|---|
| Core suite (Linux, stdlib-only) | ubuntu-latest | A | ≥169, 0 skips | Group A passes on Linux with zero third-party packages |
| Core suite (Windows, stdlib-only) | **windows-latest** | A | ≥169, 0 skips | **Group A passes on a real Windows runner** (GitHub-hosted; *not* the user's machine, *not* Claude Desktop) |
| SDK conformance | ubuntu-latest | B, E | B≥9, E≥1, 0 skips | SDK conformance + official MCP SDK lifecycle pass with pinned dev deps (`mcp` installed test-only in the job) |
| API Anything integration | ubuntu-latest | C | ≥8, 0 skips | Group C genuinely ran (pinned upstream `0a2f1c36` cloned + `npm ci` in the job) — not skip-blocked |

Evidence levels: the workflow and `ci-verify.py` assertions are VERIFIED_SOURCE
(in-repo); the run conclusions above are VERIFIED_RUNTIME on GitHub-hosted
runners, 2026-12-04, verifiable via
`gh run view 47436866359 --json jobs` (log bodies are on GitHub's results
storage, not mirrored into this repo).

## Boundary discipline

* Windows CI success ≠ Windows **Desktop acceptance**: no Claude Desktop, no
  user-machine execution is claimed. Phase 7 acceptance remains NOT_TESTED
  until `CODEX_HANDOVER.md` §4 is executed by the user.
* Groups D (Claude CLI) and F (PowerShell lifecycle) are **not** in CI yet:
  D needs the `claude` CLI (not installable as a public package here) and F
  was left to the user's machine to keep the first CI iteration honest. They
  stay NOT_TESTED.
* Skips can never turn a job green: `ci-verify.py` was added precisely because
  `run-tests.py` exits 0 on skip/blocked groups by design for local use.
