# Phase 4B project status

**PARTIAL.** A disposable Windows gateway bound to loopback, created a diagnostic log and exited gracefully. Authenticated HTTP is blocked from this Codex execution environment. Windows Claude Code was attempted with the real client. Claude Desktop is installed and its gateway compatibility remains unverified. The only upstream is the deterministic mock. **ARENA_UPSTREAM_BLOCKED**.

## Baseline

The project root is `C:\Users\kashy\OneDrive\Documents\api-arena.ai-agent`. The extracted tree contains `src/gateway`, `tests/phase4a`, `windows`, `scripts`, `config`, `fixtures`, `docs`, `handover`, `reports/phase4a`, and a historical `versions/v1` tree. The shipped handover and Phase 4A result files named in the work order are present. There is no Git repository or baseline revision in this checkout. The original ZIP and its sidecar were absent from the project and its immediate parent. The original ZIP digest and ZIP entry layout therefore remain unverified here.

Before editing, saved [a recoverable source snapshot](source-baseline.zip) and [SHA-256 inventory](source-baseline-inventory.json). The archive contains all 190 baseline files. Its SHA-256 is `1e45bc856403b909d0b5fc530deceff25675950e05848de9f3c0ce8540ae48dd`. All 77 entries from the shipped manifest matched the extracted files as received. The root excluding `versions/v1` contained 122 files. The remaining 45 include runner code, old tests and reports, fixture code, dependency and config files, and the manifest itself.

Already present were the Anthropic Messages, OpenAI Chat Completions and OpenAI Responses adapters, request validation, SSE encoders, authentication, replay handling, cancellation, two deterministic mock profiles, a stdio MCP fixture, and the Windows scripts. Historical Linux results remain available in `reports/phase4a`.

## Environment and evidence

- [Windows environment](WINDOWS_ENVIRONMENT.json)
- [Unchanged-suite results](BASELINE_TEST_RESULTS.json)
- [Windows test results](WINDOWS_TEST_RESULTS.md) and [machine-readable results](WINDOWS_TEST_RESULTS.json)
- [Bug fixes](WINDOWS_BUG_FIXES.md)
- [Claude Code CLI](CLAUDE_CODE_CLI_RESULTS.md) and [Claude Desktop](CLAUDE_DESKTOP_RESULTS.md)
- [MCP](MCP_INTEGRATION_RESULTS.md) and [streaming](STREAMING_EVIDENCE.md)
- [Security assessment](SECURITY_ASSESSMENT.md) and [compatibility matrix](COMPATIBILITY_MATRIX.md)
- [Remaining blockers](REMAINING_BLOCKERS.md) and [Phase 5 input](PHASE5_INPUT.md)

## Execution-context recovery

The minimal probe passed in ordinary, non-admin Windows PowerShell with the same Python executable that failed in Codex. Socket clients and protected DACL updates are blocked in the Codex AppContainer. The requested one-command shell escalation was automatically rejected by the managed approval policy. OneDrive did not prevent protected ACLs in the ordinary run. The original source baseline digest is unchanged.

The first ordinary validation produced protected tokens and verified reading, reuse, separation and inherited-ACL rejection. It stopped the gateway after a capture-file sharing error in the runner. A follow-up run uses captures whose lifetime covers the background process.

[Execution-context comparison](EXECUTION_CONTEXT_DIAGNOSIS.md) · [Loopback probes](LOOPBACK_DIAGNOSTICS.json) · [ACL probes](WINDOWS_ACL_DIAGNOSTICS.json) · [Official MCP SDK diagnosis](MCP_SDK_TIMEOUT_DIAGNOSIS.md) · [Client diagnosis](CLIENT_CONNECTIVITY_DIAGNOSIS.md)

## Ordinary Windows gateway and CLI verified

The packaged lab gateway returned HTTP 200 at loopback, rotated separate protected credentials, and accepted the original credential after an ordinary restart. Claude Code 2.1.335 reached the mock and returned the expected text. Native Read proved nonce round-trip and dependent local Reads worked. The official MCP SDK completed its full lifecycle and returned 42. Write permissions and Desktop remain open. [Gateway, HTTP and CLI evidence](ordinary-validation-retry/VALIDATION.json) · [Native CLI evidence](ordinary-native-validation/NATIVE_CLI.json)

## Latest native CLI check

The interactive Claude Code client reached the gateway, but recorded no MCP tool execution. The direct JSON-RPC and official SDK results still stand. Three consecutive targeted Windows overload tests passed after the second transport correction. A full core rerun on the final overload correction remains pending.
