# Windows test results

Phase 4B is **PARTIAL**. The mock was ready at the process and listener level. Full HTTP verification and native inference-client tests remain blocked in this Windows execution context.

## Tests and timing

| Run | Collected | Passed | Errors | Skipped | Time |
|---|---:|---:|---:|---:|---:|
| Unchanged core group A, bounded diagnostic rerun | 117 | 61 | 55 | 0 | See baseline JSON |
| Final portable core A | 119 | 63 | 56 | 0 | 18.675 s |
| Final Anthropic and OpenAI SDK B | 9 | 0 | 4 | 5 | 7.061 s |
| Final API Anything C | 5 | 0 | 0 | 5 | 0.002 s |
| Final official MCP SDK E | 1 | 0 | 1 | 0 | 15.027 s |
| Final Windows lifecycle F | 3 | 3 | 0 | 0 | 2.913 s |
| Focused Windows and unit regressions | 8 | 8 | 0 | 0 | 4.160 s |

The unchanged core's 117th test was the official MCP SDK and was attempted separately with a 12 s deadline. Its timeout is recorded separately from the 55 errors. The final core excludes that optional case. There were zero assertion failures in the final grouped run. Its 56 core errors comprise 54 Windows socket denials and two protected ACL tests. SDK B contains four OpenAI transport errors and five Anthropic skips because the SDK is absent. API Anything's five skips are due to the missing checkout. SDK E timed out.

```powershell
python scripts/run-tests.py --groups ABCE --repeat 1 --out reports/phase4b/baseline
python scripts/run-tests.py --groups ABCEF --repeat 1 --out reports/phase4b/verification-final
python -m unittest -v tests.phase4a.lab_profile.LabProfileScenarios.test_cc08_sequential_dependency tests.phase4a.lab_profile.LabProfileScenarios.test_cc04_echoes_client_returned_nonce tests.phase4a.sessions.ScopedContinuation tests.phase4a.windows_lifecycle
```

The unchanged command stalled and was stopped. The bounded follow-up ran the same unchanged source with a separate MCP SDK deadline. [Unchanged baseline results](BASELINE_TEST_RESULTS.json) · [Final test names and errors](verification-final/test-groups.json)

## Windows runtime checks

| ID | Test | Actual result | Status |
|---|---|---|---|
| WIN-01 | Verify original ZIP hash and extraction metadata | The original archive and sidecar were absent from the checkout and its parent. | BLOCKED |
| WIN-02 | Match imported file hashes and preserve baseline | All 77 listed checksums matched before editing. The independent snapshot contains 190 files. | PASS |
| WIN-03 | Parse scripts under Windows PowerShell 5.1 | All four scripts parsed with zero errors. | PASS |
| WIN-04 | Select a fallback port in a spaced path | PowerShell 5.1 observed an occupied port and selected the next port. | PASS |
| WIN-05 | Start via PowerShell with persistent client and administrative tokens | ACL verification stopped startup before a token file was written. Token reuse, rotation, port persistence and the packaged smoke test remain pending. | BLOCKED |
| WIN-06 | Launch a disposable foreground gateway and create a diagnostic log | Lab process bound to 127.0.0.1 with an ephemeral port, wrote its diagnostic startup line in 0.528 s, then shut down with exit code 0. | PASS |
| WIN-07 | Connect to health endpoint over real localhost HTTP | WinError 10013 after 0.011 s. Authentication, model discovery, endpoint/error responses and streaming were unreachable. | BLOCKED |
| WIN-08 | Graceful process management and stale or foreign PID handling | All three real PowerShell lifecycle regressions passed. | PASS |
| WIN-09 | Scoped state correlation | Unit tests confirmed transcript and credential isolation, concurrent matching call IDs, replay, and unknown results after restart. | PASS |
| WIN-10 | Native CLI inference | Real CLI attempted twice using the mock model. Neither attempt generated gateway HTTP traffic. | BLOCKED |
| WIN-11 | Fixture MCP lifecycle | Standalone Windows stdio passed. CLI registration listed the fixture pending approval. | PARTIAL |
| WIN-12 | Complete release integrity manifest | Verified each packaged payload digest, uniqueness, ZIP integrity, and the external sidecar on a disposable package. | PASS |

[Sanitized runtime evidence](WINDOWS_SMOKE_EVIDENCE.json) · [Windows environment](WINDOWS_ENVIRONMENT.json) · [Windows bug fixes](WINDOWS_BUG_FIXES.md)

## Execution-context recovery

- **Gate 1 passed in ordinary Windows.** All five clients returned the fixed loopback response. A second preflight passed with `C:\Python313\python.exe`, the interpreter used by Codex.
- **Gate 2 passed for protected token storage in ordinary Windows.** The actual helper generated and read separate private user and admin credentials, reused them, and rejected an inherited ACL. Rotation and the HTTP restart check are separate.
- The previous portable-suite counts above are retained. Seven direct MCP stdio tests and nine PowerShell static checks passed during recovery. An earlier focused lifecycle rerun included a disposable mock child before the ordinary TCP gate cleared and exited cleanly. Further gateway launches were deferred to ordinary Windows after both preflight checks.
- The first ordinary automated validation ended at a Windows file-sharing error while the launcher's detached child still held a capture file. STOP succeeded. The runner now retains capture files until after shutdown, and a benign detached-process regression passed.
- [First ordinary validation](ordinary-validation/VALIDATION.json) · [Loopback evidence](LOOPBACK_DIAGNOSTICS.json) · [ACL evidence](WINDOWS_ACL_DIAGNOSTICS.json) · [Opt-in state-path probe](STATE_DIRECTORY_PROBE.json)

## Ordinary gateway, clients and regression

| Gate | Observed result |
|---|---|
| 1. Minimal localhost TCP | PASS in ordinary Windows using `C:\Python313\python.exe`. |
| 2. Secure persistent token storage | PASS for generation, protected owner-only DACL, secure reading, reuse, rotation, separate admin credentials, inherited ACL rejection and restart. Changing owner to a different user was not attempted. |
| 3. Actual gateway health | PASS. The protected packaged gateway returned HTTP 200 on `127.0.0.1:8787` and reported `claude-code-lab`. PowerShell smoke passed 6/6. |
| 4. Portable HTTP and SSE coverage | PARTIAL. Live streaming and protocol checks passed, with an intermittent Windows connection-cap test still under verification. |
| 5. Real CLI inference | PASS. Claude Code 2.1.335 sent Messages and received the mock reply using the exact fixture ID. |
| 6. Native CLI local tools | Read, nonce round-trip and dependent Reads passed. File creation and denial were not exercised because the noninteractive client offered no Write tool. |
| 7. Local MCP execution | Direct stdio and official SDK passed. CLI fixture approval and invocation are tracked independently. |
| 8. Claude Desktop connection | PASS in Desktop’s configuration test. The UI reported two models and a successful mock inference probe. Code-tab validation remains separate. |
| 9. Desktop local tools | NOT_TESTED. |

| Ordinary suite run | Collected | Passed | Assertion failures | Execution errors | Skipped | Duration |
|---|---:|---:|---:|---:|---:|---:|
| Core before overload patch | 119 | 118 | 0 | 1 | 0 | 50.882 s |
| Core after first overload patch, run 1 | 119 | 118 | 0 | 1 | 0 | 51.291 s |
| Core after first overload patch, run 2 | 119 | 119 | 0 | 0 | 0 | 49.998 s |
| Python OpenAI and Anthropic SDK | 9 | 4 | 0 | 0 | 5 | See raw report |
| Official MCP SDK | 1 | 1 | 0 | 0 | 0 | See raw report |
| Windows lifecycle | 3 | 3 | 0 | 0 | 0 | See raw report |

The only ordinary core error was `test_thread_cap_enforced` with WinError 10053 during the read of the overload response. The first patch added a bounded half-close and drain. A second change consumes the beginning of the rejected request before sending the 503 and keeps the whole drain bounded. The HTTP expectation was kept intact. The five SDK skips are the absent optional Anthropic Python SDK. [Ordinary suite results](ordinary-validation-retry/suite/test-groups.json) · [Repetition details](ordinary-native-validation/suite/test-groups.json)

## Latest targeted overload retest

Three fresh ordinary Windows runs of `tests.phase4a.http_hardening.HttpHardening.test_thread_cap_enforced` passed after reading a bounded prefix before the 503. Their durations were 2.290 s, 2.680 s and 2.340 s. The same launcher then closed the interactive CLI test and stopped its gateway. A complete core rerun on this exact transport revision has yet to be recorded. [Targeted repeats](CLI_MCP_INTERACTIVE.json)

## Phase 4C reconciliation (2026-12-05)

The latest ordinary PowerShell Desktop probe ran the portable core Group A twice: 119/119 passed on each run, 0 failures, 0 errors and 0 skipped each time (51.412 s and 50.696 s). This resolves the earlier 54 socket errors and two ACL errors for the authorized ordinary Windows context. An ordinary-Windows run before this probe also recorded 119/119 passing after transport fixes. The restricted Codex execution context remains constrained: a new gateway start attempt failed token-file DACL validation in its AppContainer-backed temp path. That does not contradict ordinary-Windows success.

The Desktop probe's stop helper passed and its log says `gateway stopped`; current `netstat` inspection found no listener on 8787. Thus the gateway is not currently available. The probe's TemporaryDirectory cleanup removed the associated state directory and token file. Do not treat this as a still-running gateway or reuse a fresh token without updating the existing Desktop profile.
