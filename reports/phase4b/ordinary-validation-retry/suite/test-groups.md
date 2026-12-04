# Phase 4A test groups

Generated: 2026-12-04T19:38:37Z

Environment: Python 3.13.3, platform Windows-11-10.0.26300-SP0, Node 26.13.1, SDKs anthropic=None openai=2.30.0 mcp=1.27.0

| Group | Tests | Status | Failures | Skips | Flaky |
|---|---|---|---|---|---|
| A | 119 | FAIL | 1 | 0 | 0 |
| B | 9 | PASS | 0 | 5 | 0 |
| E | 1 | PASS | 0 | 0 | 0 |
| F | 3 | PASS | 0 | 0 | 0 |
| D | — | EXTERNAL | — | — | — |

## Skips (with reasons)

* B: `test_count_tokens` — SKIP: anthropic pip package not installed (pip install anthropic)
* B: `test_error_raised_for_bad_request` — SKIP: anthropic pip package not installed (pip install anthropic)
* B: `test_plain_message` — SKIP: anthropic pip package not installed (pip install anthropic)
* B: `test_streaming_messages` — SKIP: anthropic pip package not installed (pip install anthropic)
* B: `test_tool_use_roundtrip` — SKIP: anthropic pip package not installed (pip install anthropic)
