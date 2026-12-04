# Phase 4A test groups

Generated: 2026-12-04T18:54:02Z

Environment: Python 3.13.3, platform Windows-11-10.0.26300-SP0, Node 26.13.1, SDKs anthropic=None openai=2.30.0 mcp=1.27.0

| Group | Tests | Status | Failures | Skips | Flaky |
|---|---|---|---|---|---|
| A | 119 | FAIL | 56 | 0 | 0 |
| B | 9 | FAIL | 4 | 5 | 0 |
| C | 5 | NOT_TESTED | 0 | 5 | 0 |
| E | 1 | FAIL | 1 | 0 | 0 |
| F | 3 | PASS | 0 | 0 | 0 |
| D | — | EXTERNAL | — | — | — |

## Skips (with reasons)

* B: `test_count_tokens` — SKIP: anthropic pip package not installed (pip install anthropic)
* B: `test_error_raised_for_bad_request` — SKIP: anthropic pip package not installed (pip install anthropic)
* B: `test_plain_message` — SKIP: anthropic pip package not installed (pip install anthropic)
* B: `test_streaming_messages` — SKIP: anthropic pip package not installed (pip install anthropic)
* B: `test_tool_use_roundtrip` — SKIP: anthropic pip package not installed (pip install anthropic)
* C: `test_node_satisfies_engines` — SKIP: api-anything checkout not found
* C: `test_startup_against_mock_gateway` — SKIP: api-anything checkout not found
* C: `test_no_gateway_core_dependency_on_repo` — SKIP: api-anything checkout not found (set API_ANYTHING_DIR)
* C: `test_package_metadata_engines_requirement` — SKIP: api-anything checkout not found (set API_ANYTHING_DIR)
* C: `test_repo_head_is_pinned_commit_or_descendant` — SKIP: api-anything checkout not found (set API_ANYTHING_DIR)
