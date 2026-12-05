# V11 Windows acceptance record

**Status: PARTIAL.** This record distinguishes installed-machine results from historical hosted CI and V10-owned-fixture evidence. No live Arena inference was attempted; `ARENA_UPSTREAM_BLOCKED` remains in force.

## Repository and host

- Actual local HEAD: `b695d41c932d359d78f9369cf33c21a2e6b411d5` (merge commit; reported V10 PR head `1d17367234057e9f527f7c522ee1e72ea9447a02` is its second parent).
- Cached refs: `origin/main` and `origin/HEAD` at local HEAD; cached PR ref `origin/arena/44fad694-api-arena-ai-agent` at the reported PR head. Live remote refs not verified because network/DNS access failed.
- Working tree was clean before this acceptance. Reports under `reports/phase11/` are currently untracked. No source changes or credentials changed.
- Windows 11 Pro `10.0.26300`; Python `3.13.3`; PowerShell `7.6.10`; Git `2.49.0`; Node `26.13.1`; Claude Code `2.1.335`; Claude Desktop package `18.35363.2.0`; project `.venv` present.
- Existing protected state `%LOCALAPPDATA%\ArenaGateway-Phase4G` exists with owner-only DACL. Existing gateway was verified as PID 19552, process start `2026-12-05 11:40:28 +05:30`, listening only on `127.0.0.1:8788`; it reports the prior `claude-code-lab` lab upstream. Tokens were not inspected or rotated.

## Current Windows test runs

Commands were run from the project root using the project virtual environment in an installed Windows PowerShell terminal.

| Group | Command | Collected | Result |
|---|---|---:|---|
| A, run 1 | `python scripts/run-tests.py --groups A --repeat 2 --out reports/phase11/group-a` | 200 | 199 pass, 0 failures, 1 error, 0 skips. Runner report contains one run despite `--repeat 2`. |
| A, run 2 | `python scripts/run-tests.py --groups A --repeat 1 --out reports/phase11/group-a-second` | 200 | 199 pass, 0 failures, 1 error, 0 skips. |
| B | `python scripts/run-tests.py --groups BE --repeat 1 --out reports/phase11/group-be` | 18 | PASS, 18 pass. |
| E | Same combined command as B | 1 | PASS, 1 pass. |
| F | `python scripts/run-tests.py --groups F --repeat 1 --out reports/phase11/group-f` | 4 | FAIL, 4 failures and 1 cleanup error. Child PowerShell rejected unsigned local scripts; the worker cleanup test reported its temp directory remained in use. No execution-policy bypass was used. |
| C | Not run | — | NOT_TESTED: pinned checkout `0a2f1c362efb27bc5cc35dc770aff4bf464fbad7` is absent; no install/network operation was attempted. |
| D | Not run | — | NOT_TESTED: actual Claude Code CLI acceptance must be performed separately. |

The Group A error is `tests.phase4a.security.TokenHandling.test_token_file_roundtrip_and_permissions`: a child `powershell.exe` could not load `Microsoft.PowerShell.Security` for `Get-Acl`. An interactive `Get-Acl` check succeeded and confirmed the temp directory's ACL is protected. This is not a failing ACL assertion. Group F's child PowerShell error was an unsigned-script execution-policy rejection. These are Windows command-environment limitations that still require resolution to complete lifecycle validation.

## V10 source and optional dependency review

Current source implements a private JSON Lines worker over subprocess stdin/stdout, launched as `python -P -u -m gateway.upstream.owned_worker`. The worker is an owned deterministic contract fixture; it is explicitly not Arena inference. Worker handshake/session identity, structured tool calls, call-ID correlation, correlated client results, sequential continuation, timeout/expiry/cancel/shutdown are implemented. Cancellation terminates the shared worker generation and invalidates sessions; independent per-session cancellation is not supported. The V10 test evidence reports one MCP operation through its controlled worker path, but this is not actual Desktop acceptance.

The optional API Anything pin is `0a2f1c362efb27bc5cc35dc770aff4bf464fbad7`. Existing `V10_DEPENDENCY_SECURITY.json` records 1 critical and 2 moderate vulnerable transitive packages. The exact vulnerable ranges and fixed versions are:

- `cross-spawn` installed `7.0.6`: critical `GHSA-ghv9-86vm-4v8m` and high `GHSA-m6qr-m48x-3xhh`, `GHSA-w3gc-668g-rf8f`. `7.1.0` addresses the first two; `7.1.1` is needed to clear the third. (The audit summary counts the affected package at its highest severity.)
- `@hono/node-server` installed `2.1.5`: moderate `GHSA-jpvv-r467-5p4w` and `GHSA-qv5m-9pm6-hqp3`. Fixed release: `2.1.6`.
- `hono` installed `4.13.14`: moderate `GHSA-4m76-xfj5-7975`, `GHSA-h7mg-cq63-vhpq`, `GHSA-46wx-v44x-9hh2`, `GHSA-4h7h-rv7c-7m2v`, and `GHSA-3gg2-335m-rxc6`. Fixed release: `4.13.16`.

The dependency is not a gateway or worker runtime dependency. The pinned package lock confirms the vulnerable packages are installed, but does not prove which vulnerable functions the owned-fixture CLI path reaches. The owned test path uses a local HTTP fixture, isolated API Anything home, a project-scoped catalog, and `--no-learn`; it avoids user-controlled command names/arguments and external services. That bounds the tested workflow but does not establish that vulnerable code is unreachable or resolve the advisories. The pin was not changed. Do not expose it to untrusted services or broad personal catalogs. V10 reports an 8/8 Group C pass on a separate prepared checkout; that is historical and not a current Windows result.

## Installed worker and client acceptance

The previous gateway stopped through its identity-checking launcher. Worker mode started on the existing `127.0.0.1:8788` state with lifecycle tracing enabled for acceptance. The smoke script passed six of six checks. The worker launched lazily, as designed. Before final restart, gateway PID `8420` had worker PID `13228`, with the worker parent matching the gateway PID and command `C:\ProgramData\anaconda3\python.exe -P -u -m gateway.upstream.owned_worker`. Health reported `owned-contract-worker`, `is_mock=true`, `is_real_model=false`, `is_arena=false`, `actual_reasoning=false`; offered IDs were `mock-claude-model` and `lab-mock-claude`.

After all client scenarios, the gateway was stopped with the reviewed identity-checking script and restarted with the same protected state and port, omitting `-TraceLifecycle`. Final smoke: **PASS, 6/6**. A final authenticated health check reported worker PID `5744`, parent gateway PID `27588`, command under the project `.venv` (`python.exe -P -u -m gateway.upstream.owned_worker`), and the same explicit fixture identity. The client and administrative token file write times remained `2026-12-05T06:10:28.8125134Z` and `2026-12-05T06:10:28.8145141Z`; token values were never displayed. The prior trace file remains as historical protected state; lifecycle tracing was not enabled on the final restart.

The scripts were reviewed, then only the needed files were unblocked and invoked in child PowerShell with `RemoteSigned`; no bypass or machine policy change was used. The state directory remained the existing `%LOCALAPPDATA%\ArenaGateway-Phase4G` with protected ACLs.

| Acceptance | Result | Evidence and limits |
|---|---|---|
| Gateway, loopback and smoke | PASS | Final gateway at `127.0.0.1:8788`; six smoke checks pass. |
| Worker private subprocess identity | PASS | Authenticated health PID matched a distinct child `python.exe`; parent PID matched gateway; owned JSONL worker module command. |
| Health/model identity | PASS | `owned-contract-worker`; mock fixture only; offered IDs `mock-claude-model`, `lab-mock-claude`; no Arena reasoning. |
| Native Claude Desktop MCP `fixture_value` | PARTIAL | Fixture audit started at 2 entries and ended at 3 with one new successful invocation returning `answer=42`. Desktop showed the result. The full lifecycle trace contains a second distinct issued call ID and replayed result rows; exactly one structured request and matching client correlation are not established. No duplicate audit side effect was observed in the one new record. No Desktop replay experiment was run. |
| Native Read | PARTIAL | Native Read returned fresh nonce `3675...3808`; worker continuation/correlation did not complete. |
| Native Write | PARTIAL | Manual permission prompt was approved once. Native file was written (56 bytes; SHA-256 `EE27B77C8A57C21C8E94858579C5A4E89A18F1237574D08697A99217B7EFDAE3`). Worker continuation/correlation did not complete. |
| Native Edit | PARTIAL | Native Edit approved. File changed from `EDIT_BEFORE` (11 bytes; SHA-256 `F21254DB6035DC7A8FC002604C95B65216FF933B6D2E5B23A3365FA6C3F7E07A`) to `EDIT_AFTER\n` (10 bytes; SHA-256 `22AEFB3DF38D19DCF9583A31906E78D6F2EA85E2240356D371D70F6467F3547C`). Worker continuation/correlation did not complete. |
| Independent native Reads | PARTIAL | Two actual native Reads returned distinct fixture values `READ_A=69a213aba8af40eea0f8c0452855e6a8` and `READ_B=67677dbf44b542f98ee3a2f860508101`; distinct correlated worker results were not established. |
| Sequential dependent Reads | PARTIAL | First native Read occurred; worker reported no current result and did not issue the selector-dependent second Read. No retry was made. |
| Permission denial | PASS (operation) / PARTIAL (worker chain) | In a fresh Manual session, explicit Deny was selected for a real Write and sentinel target bytes/hash remained unchanged (`1D06D81D17295FB4266C6D4DFBB32E3A15678552C8CC5F72851B450C4BEEF186`). No substitute or retry. Worker continuation did not complete. |
| Duplicate-operation safety | PARTIAL | No second successful fixture audit entry appeared for the tested Desktop MCP instruction. Trace contains two issued IDs, so exactly-one request acceptance remains unproven. Historical cause remains unknown. |
| API Anything worker path | BLOCKED | Required pinned checkout `0a2f1c362efb27bc5cc35dc770aff4bf464fbad7` absent. No install, external service, personal catalog, or operation was used. `owned-api-anything-health` remains unexecuted on Desktop. |
| Claude Code CLI | FAIL / PARTIAL connectivity | Installed CLI `2.1.335`, pointed only at loopback and offered model `mock-claude-model`, rejected it as `claude-code:unrecognized_model` and retried; Ctrl+C stopped the loop. Gateway model discovery flag did not change the result. No native CLI tool operation was accepted. Environment overrides were restored in `finally`; token was not printed. |
| Session isolation and historical replay | NOT_TESTED | Desktop worker continuation/correlation failure prevented a safe end-to-end check. No historical replay was sent. |
| Cancellation/shared-worker behavior | PARTIAL | Harmless CC-12 stream was stopped in Desktop after it entered retrying request failures. Authenticated health then reported worker `unavailable`; no owned worker process remained. Gateway remained responsive. Late-result rejection and explicit failures of other affected sessions were not independently exercised; no late result was submitted. Independent per-session cancellation is unsupported by design. |
| Trace rotation | PASS | Isolated probe wrote 480 records from 8 concurrent writers at 4096-byte max and 2 backups. Rotation occurred; all three retained files were within bound, had private DACLs and valid JSON. Temporary probe files and process overrides were removed/restored. Existing trace remains protected and was not published. |
| Secure shutdown and restoration | PASS | Worker exited on process-scoped cancellation with no orphan. Gateway was stopped through its reviewed launcher and deliberately restarted on the same state; tokens were preserved. Normal operation is now tracing-off. |

The Desktop sessions repeatedly showed the lab fixture error `existing tool chain without a current result; delivery/completion is uncertain. No operation was reissued`. Native side effects that were observed are reported separately from incomplete worker continuation. The cause is not established; no speculative source fix was made.

## Final assessment

Overall **PARTIAL**. The merged worker contract and Windows gateway startup are functional at the process/smoke level, and native filesystem and MCP actions were observed through installed Claude Desktop. End-to-end Desktop correlation/continuation, exactly-one MCP request, CLI model discovery and API Anything acceptance remain unresolved. Group A/B/E/F/C results and optional dependency caveats are recorded above. No live Arena inference was attempted; `ARENA_UPSTREAM_BLOCKED` remains in force. No source changes, branch, commit or PR were necessary. Hosted CI is historical evidence and does not establish native Desktop behavior.
