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
