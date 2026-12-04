# Claude Code CLI on Windows

Installed version **2.1.335**, verified with `claude.cmd --version`. The npm shim invokes the native Windows `claude.exe`. In isolated tests the process received a generated gateway Bearer token, an exact loopback base URL, a fresh configuration directory and a disposable working directory. No existing credentials or user MCP server configurations were loaded for inference. The connectivity probe used `--bare --strict-mcp-config` and supplied `--model lab-mock-claude`.

| Test | Status | Actual observation |
|---|---|---|
| CC-W01 Connectivity | BLOCKED | No HTTP request was recorded during either client attempt. Direct HTTP in the same execution environment failed with WinError 10013. |
| CC-W02 Model selection | PARTIAL | Both attempts emitted `unrecognized_model` for `lab-mock-claude`, including with `ANTHROPIC_CUSTOM_MODEL_OPTION`. They timed out after 15 and 12 seconds. The diagnostic alone does not show whether a reachable gateway would complete a turn. |
| CC-W03 Plain text | BLOCKED | `hello` yielded no reply. |
| CC-W04 Streaming | NOT_TESTED | Requires a connected client. |
| CC-W05 Native Read | NOT_TESTED | No model turn reached the gateway. |
| CC-W06 Local nonce continuation | NOT_TESTED | No native Read or real tool result was observed. |
| CC-W07 Approved file creation | NOT_TESTED | No interactive approval was attempted. |
| CC-W08 Permission denial | NOT_TESTED | No client-issued write request. |
| CC-W09 Multiple tools | NOT_TESTED | Requires a connected client with Read and the local fixture. |
| CC-W10 Sequential tools | NOT_TESTED | Unit coverage for the mock's dependent read. |
| CC-W11 Native MCP | PARTIAL | `claude.exe mcp list` found the disposable server and reported pending approval. Discovery of tools and invocation remain unverified. |
| CC-W12 Cancellation | NOT_TESTED | No client stream existed to cancel. |
| CC-W13 Replay | NOT_TESTED | No prior result in the client. |
| CC-W14 Independent conversations | NOT_TESTED | Store-level tests passed, client isolation remains open. |
| CC-W15 Restart | NOT_TESTED | A client session was never established. |
| CC-W16 Clean shutdown | PARTIAL | Gateway exited cleanly after each attempt. Clean resolution of an active CLI turn was unverified. |

The exact commands, durations, process results and sanitized logs are in [Windows smoke evidence](WINDOWS_SMOKE_EVIDENCE.json). Phase 4A's Linux CLI results were reported for version 2.1.197.

## Execution-context recovery

The same-Python control passed in ordinary PowerShell, so SDK-free TCP denial is confined to the Codex AppContainer. The earlier model diagnostic has not by itself established a CLI model-selection failure. The next CLI run uses a verified authenticated loopback endpoint and an isolated profile. [Client connectivity diagnosis](CLIENT_CONNECTIVITY_DIAGNOSIS.md)

## Verified ordinary Windows behavior

| Test | Result |
|---|---|
| CC-W01 / W02 / W03 / W04 | PASS. CLI used the exact mock ID, sent Messages, and showed streaming events and the mock reply. The unrecognized-model diagnostic still appeared even on successful sessions. |
| CC-W05 / W06 | PASS. Native Read returned the locally generated nonce, and the mock quoted it in CC-04. |
| CC-W07 / W08 | NOT_TESTED. The noninteractive client supplied no Write tool, so neither scoped rule received a file request. Both target files remained absent. |
| CC-W10 | PASS. The client read `lab-fixture.txt`, then read `lab-fixture-zero.txt` because of the first returned marker. |
| CC-W13 | PASS for CLI resume. The client resumed the same session ID and the next mock turn returned HTTP 200 without a replay error. |
| Remaining interactive and per-conversation checks | See separate CLI MCP and Desktop evidence. |

[Authenticated client smoke](ordinary-validation-retry/VALIDATION.json) · [Native Read, replay and permission transcripts](ordinary-native-validation/NATIVE_CLI.json)

The isolated interactive client also reached the gateway. The attempt recorded no fixture invocation. Native CLI MCP and simultaneous Read plus MCP therefore remain open even though the standalone SDK passed. [Interactive CLI evidence](CLI_MCP_INTERACTIVE.json)
