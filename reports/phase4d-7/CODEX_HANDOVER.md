# Codex handover — api-arena.ai-agent (Phases 4D–7 state, Windows acceptance)

Written 2026-12-04 by the Arena Agent session that completed Phases 4D, 4E, 4F,
the CI setup, the Phase 5 gate, and this handover. Audience: Codex (or any
agent) working on the user's **Windows** machine at
`C:\Users\kashy\OneDrive\Documents\api-arena.ai-agent`, plus the user.

## 1. Where the work stands

Branch: `arena/3066ceb0-api-arena-ai-agent` (pushed; PR references this branch).
Do **not** rename it, force-push, or rebase published history.

| Commit | Content |
|---|---|
| `baaa7dc` | Initial import (pre-existing) |
| `76fe163` | Baseline evidence (`reports/phase4d-7/BASELINE_*`) at unmodified `baaa7dc` |
| `5631fbd` | BUG-01 (Edit/Write selection + multi-Read), BUG-02 (continuation correlation), BUG-04 (test registration) |
| `e76a9ac` | BUG-03 (exact MCP/native tool selection, loose matching deleted), MCP server identity + sanitized audit |
| `de96c31` | Phase 4F: API Anything integration (owned fixture, harness, 8 Group C tests) |
| `590451c` | CI workflow (Linux+Windows), runner self-sufficiency, Phase 4E evidence |

Test state at handover (Linux sandbox, `.venv`, 2026-12-04):
**A 169 PASS · B 9 PASS · C 8 PASS · E 1 PASS = 187 passed, 0 failed, 0 skipped**
(`reports/tmp/phase4f-full/test-groups.json`, re-run clean without PYTHONPATH).
Groups D and F were **not runnable in the Linux sandbox** (no `claude` CLI, no
PowerShell) — they are the Windows machine's job, see §4. Never report those
skips as passes.

## 2. Invariants (do not break)

* **Never** contact `https://api.arena.ai` in any form (no SDK defaults,
  redirects, proxies, fallbacks, templates, test shortcuts). `ARENA_UPSTREAM_BLOCKED`
  is retained; see `reports/phase4d-7/UPSTREAM_GATE.md` (Phase 5 verdict: gate
  failed, no adapter — that decision needs new *authorized* evidence to change).
* Gateway never executes the client's native tools itself, never fabricates
  approval, never substitutes operations.
* Tracing stays **optional and default-off**; never log auth keys, cookies, raw
  prompts, system instructions, private tool arguments, file contents, MCP
  credentials; never commit real runtime traces.
* API Anything stays isolated from gateway core (subprocess-level only); its
  tests touch **owned local fixtures only** (`fixtures/local_api/`), pinned
  upstream commit `0a2f1c362efb27bc5cc35dc770aff4bf464fbad7`.
* Do not automate graphical approval decisions or bypass client security.
  Unexecuted acceptance stays `NOT_TESTED`.
* Do not weaken Windows ACLs, execution policy, firewall, or TLS; no
  permission-bypass flags.
* Evidence discipline: VERIFIED_SOURCE / VERIFIED_RUNTIME / NOT_TESTED /
  BLOCKED / PASS / FAIL / PARTIAL; never collapse Linux results into Windows
  or Desktop claims; never count skipped as passed; never invent counts.

## 3. Running the suites on Windows

From the repo root in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt   # dev pins; Group B/E need these
# Group A (core, stdlib-only) — expect 169 passed
.\.venv\Scripts\python scripts\run-tests.py --groups A --repeat 1 --out reports\tmp\win-a
# Group B (SDK conformance) — expect 9 passed
.\.venv\Scripts\python scripts\run-tests.py --groups B --repeat 1 --out reports\tmp\win-b
# Group C (API Anything) — needs Node >= 22.13 and the pinned checkout:
#   git clone https://github.com/goodnight000/api-anything.git $HOME\review\api-anything
#   cd $HOME\review\api-anything; git checkout 0a2f1c362efb27bc5cc35dc770aff4bf464fbad7; npm ci
# then expect 8 passed; without it the group SKIPs with reasons (never a fake pass)
.\.venv\Scripts\python scripts\run-tests.py --groups C --repeat 1 --out reports\tmp\win-c
# Group E (official MCP SDK lifecycle) — expect 1 passed
.\.venv\Scripts\python scripts\run-tests.py --groups E --repeat 1 --out reports\tmp\win-e
# Group F (Windows lifecycle, needs PowerShell 5.1+) — expect 3 passed or 3 skips with reasons
.\.venv\Scripts\python scripts\run-tests.py --groups F --repeat 1 --out reports\tmp\win-f
```

If any Group A test fails on Windows, treat it as a real portability regression:
reproduce, capture the runner JSON, and fix — do not edit the expected counts.

CI already covers A (ubuntu + windows), B, E and C (pinned checkout built in
CI): `.github/workflows/ci.yml`, with `scripts/ci-verify.py` enforcing PASS +
0 failures + 0 skips + minimum counts, so a green job can never hide a skip.
First verified runs: `reports/phase4d-7/CI_EVIDENCE.md` (run 47436866359 at
`e973787`: Linux A=169, **Windows A=169**, B=9, E=1, C=8, all 0 skips). Note
the Windows result is a GitHub-hosted runner — real Windows evidence for the
suite, but still **not** the user's machine and **not** Claude Desktop.
Check newer runs with `gh run list --branch arena/3066ceb0-api-arena-ai-agent`
and read failures via `gh run view <id> --log-failed`.

## 4. Phase 7 local acceptance (Windows + real client) — NOT_TESTED here

These steps require the user's machine and a human at the keyboard. They were
**not executed** in the Linux sandbox and must not be described as done.

### 4.1 Gateway smoke on Windows

```powershell
.\windows\START-GATEWAY.ps1          # loopback bind, token in private state dir
.\windows\TEST-GATEWAY.ps1           # local protocol smoke
.\windows\STOP-GATEWAY.ps1
```

Expected: gateway starts, smoke passes, stop is clean. Optional tracing:
add `-TraceLifecycle` to START; verify `gateway-lifecycle.jsonl` contains no
prompt/argument material (only digests, hashes, IDs) and delete it afterwards
unless the user wants to keep it locally.

### 4.2 Native tool scenarios against the real client

The deterministic upstream (`src/gateway/upstream/lab.py`) implements scenarios
CC-01..CC-14 (sequential chain, Edit, multiple Read, permission lifecycle,
cancellation, replay, session isolation). Historical results:
`reports/phase4c/NATIVE_EXECUTION_REPORT.md` — C01 PASS (user-run), C02 PASS,
C03/C05/C06-continuation NOT_TESTED, C04 PARTIAL, MCP local BLOCKED.

To accept the BUG-01..04 fixes on the real client: start the gateway with the
lab upstream, connect the client, and run the scenario prompts from that report.
For each: capture the client-visible behavior, the gateway log lines, and the
state transitions; record PASS/FAIL per scenario with the evidence. The
in-process equivalents now all pass (Group A, 169) — the point here is only
the real-client path.

### 4.3 MCP fixture retry (historical Desktop "Blocked")

Diagnosis so far (`reports/phase4d-7/NATIVE_MCP_INTEROP.md` §2): the Phase 4C
block happened client-side before server receipt (audit file absent while the
stdio smoke test passed). Since then the server identity is stable
(`phase4c-fixture-mcp`) and every invocation writes a sanitized audit record.

Retry procedure (from `reports/phase4c/NATIVE_EXECUTION_REPORT.md`, unchanged
safety rules): fresh local session with exactly the workspace
`reports\phase4c\mcp-fixture-workspace`, **Manual** permission mode, trust only
that workspace, approve only the `phase4c-fixture` server, then prompt:

```
CC-09: Call the project MCP fixture_value tool with key answer and report the result.
```

Outcomes:
* Success → fixture audit JSONL gains a record, result 42 returns, CC-10 shows 42. Record PASS + evidence.
* Blocked again → **stop, capture the displayed reason verbatim, do not bypass.**
  With the audit file present/absent you can now localize the block precisely
  (dispatch vs server-side). Record FAIL/BLOCKED with the reason.

### 4.4 Windows-only lifecycle (Group F)

`windows/` scripts + `tests/phase4a/windows_lifecycle.py` cover start/stop/state
handling. Run Group F on the Windows machine and record the real result.

## 5. Outstanding work (matrix)

| Stage | State | Evidence / next |
|---|---|---|
| 1. Gateway core (HTTP/state/streaming/sessions) | DONE, VERIFIED_RUNTIME (Linux) | Group A 169; `reports/phase4d-7/` |
| 2. Protocol surfaces (Anthropic, OpenAI chat/responses) | DONE, VERIFIED_RUNTIME (Linux) | Group A protocols + B 9 |
| 3. Native sequential execution / Edit / multi-Read (4D) | DONE in-process; real-client re-acceptance NOT_TESTED | Group A 45 contract tests; §4.2 |
| 4. Permission / cancellation / replay / session isolation (4D) | DONE in-process; real-client re-acceptance NOT_TESTED | Group A; §4.2 |
| 5. Native MCP interop (4E) | Local PASS (stdlib + official SDK); Desktop "Blocked" root cause NOT_TESTED | `NATIVE_MCP_INTEROP.md`; §4.3 |
| 6. API Anything integration (4F) | DONE, VERIFIED_RUNTIME (Linux), pinned upstream | `API_ANYTHING_INTEGRATION.md`; Group C 8 |
| 7. Sanitized tracing / session hardening | DONE, default-off; Windows trace check NOT_TESTED | `docs/phase4c-sanitized-tracing.md`; §4.1 |
| 8. CI (Linux+Windows Actions) | DONE — first runs green with self-verifying evidence (Linux+Windows A=169, B=9, E=1, C=8, 0 skips) | `CI_EVIDENCE.md`; `.github/workflows/ci.yml` |
| 9. Upstream transport (5/6) + Desktop acceptance (7) | GATE FAILED (blocked, by decision); acceptance NOT_TESTED | `UPSTREAM_GATE.md`; §4 |

## 6. Evidence index (all under `reports/phase4d-7/`)

* `BASELINE_INVENTORY.json`, `BASELINE_TEST_RESULTS.json` — unmodified `baaa7dc`
* `BUG_REPRODUCTION.md` — BUG-01..04 repro + fix verification (measured counts)
* `API_ANYTHING_INTEGRATION.md`, `api-anything-integration.json` — Phase 4F
* `NATIVE_MCP_INTEROP.md` — Phase 4E + Desktop diagnosis
* `UPSTREAM_GATE.md` — Phase 5 verdict (blocked retained)
* `CODEX_HANDOVER.md` — this file

Historical (do not rewrite): `reports/phase4a|4b|4c/`.

## 7. Honesty statement (carried forward)

Everything labeled VERIFIED_RUNTIME in this handover ran on the Linux sandbox
of the Arena Agent session, at the commits listed in §1, on 2026-12-04. No
Windows, Claude Desktop, or real-client execution was performed there; those
remain NOT_TESTED until the user's machine produces evidence. Skipped tests
(Groups C-without-checkout, D, F) are never counted as passed. No Arena
service was contacted at any point.
