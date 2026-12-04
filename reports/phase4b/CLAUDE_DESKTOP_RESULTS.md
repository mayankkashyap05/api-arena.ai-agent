# Claude Desktop Windows Code tab

**VERIFIED_RUNTIME** for the Start menu registration `Claude_pzs8sxrjxfjjc!Claude`. Package-version enumeration returned access denied. The installed version, UI fields, TLS behavior and Code-tab routing remain unverified. No Desktop settings were changed.

The [up-to-date configuration guide](../../windows/guides/claude-desktop.md) supersedes the older Windows guide's compatibility claim. Anthropic documents Gateway and Bearer in the developer form, and model discovery filters for recognizable Claude IDs. The gateway advertises `lab-mock-claude` and `mock-claude-model`. Try a literal mock ID where the app supports an explicit model list. Anthropic's support policy excludes routing to non-Claude models. [Desktop 3P documentation](https://claude.com/docs/third-party/claude-desktop/gateway) · [Claude Code gateway support](https://code.claude.com/docs/en/llm-gateway)

The following sequence retains CC-D01 through CC-D16 from the shipped handover. Preparation reflects the actual mock's fixed fixture paths. All results below currently have no observed Desktop request, client response, or Desktop-originated gateway log entry.

| Test | Preparation and exact action or prompt | Expected observable evidence | Status |
|---|---|---|---|
| CC-D01 Connectivity | Start the verified gateway and configure the form. Ask `hello`. | Streaming Messages POST and the mock banner. | BLOCKED |
| CC-D02 Model discovery | Inspect the picker for `lab-mock-claude`; ask `hello` on that ID. | Models GET if automatic discovery is used, and a successful Messages POST. | NOT_TESTED |
| CC-D03 Plain text | Ask `hello`. | CC-01 response without a tool call. | NOT_TESTED |
| CC-D04 Streaming | Ask `stream this answer`. | Incremental text and a terminal Messages SSE event. | NOT_TESTED |
| CC-D05 Native Read | Put a harmless string in `lab-fixture.txt`. Ask `read the file lab-fixture.txt`. | Client Read event followed by a tool result in Messages. | NOT_TESTED |
| CC-D06 Nonce continuation | Write a fresh local random nonce into `lab-fixture.txt`. Ask `read the file lab-fixture.txt and tell me the nonce you saw`. | Continuation contains the file nonce. The tool-call nonce, when present, is independent. | NOT_TESTED |
| CC-D07 Approved creation | Start an interactive session with native Write available. Ask `cc-05 create a file`, then approve the specific request. | Client creates `lab-disposable-write.txt` in the disposable workspace. | NOT_TESTED |
| CC-D08 Denial | Start a fresh fixture workspace. Ask `cc-05 create a file`, then deny the request. | File remains absent. If the client sends an error result, lab replies CC-06 without retry. | NOT_TESTED |
| CC-D09 Multiple tools | Enable Read and the single approved MCP fixture. Ask `use two tools`. | Two independent structured calls and two correlated results. | NOT_TESTED |
| CC-D10 Sequential tools | Set `lab-fixture.txt` to `NEXT_FIXTURE=zero` and create `lab-fixture-zero.txt` with a distinct harmless value. Ask `sequential chain: read lab-fixture.txt`. | The first result selects a second Read of `lab-fixture-zero.txt`. A normal continuation follows. | NOT_TESTED |
| CC-D11 MCP discovery | Register and approve the stdio fixture. Ask `check the mcp fixture`. | The actual client-discovered tool name appears in the tool registry. | NOT_TESTED |
| CC-D12 MCP execution | Ask `cc-10 call the fixture mcp tool`. | The stdio fixture process returns the answer value 42 and the gateway reports a continuation. | NOT_TESTED |
| CC-D13 Cancellation | Ask `cancel this long stream`, then click Stop. | Stream halts and the gateway records the lifecycle event. | NOT_TESTED |
| CC-D14 Historical replay | In the conversation after CC-D06, ask `continue from the previous result`. | Full history can replay without a duplicate-result conflict. | NOT_TESTED |
| CC-D15 Isolation | Start a fresh conversation and ask `hello`. | New conversation state and no prior tool result in the reply. | NOT_TESTED |
| CC-D16 Restart | Restart the gateway without rotation and start a fresh Code turn with `hello`. | Prior token remains valid. A fresh request succeeds. | NOT_TESTED |

The first graphical step after a successful HTTP smoke test is to open **Claude Desktop → Help → Troubleshooting → Enable Developer Mode** if the Developer menu is missing. Use **Developer → Configure Third-Party Inference** to inspect the installed form. Capture the app version and whether the form is editable before changing any existing configuration.

## Execution-context recovery

Ordinary Windows TCP and protected ACLs passed. Desktop settings remain untouched while authenticated gateway and actual CLI validation proceed in ordinary PowerShell. [Execution-context comparison](EXECUTION_CONTEXT_DIAGNOSIS.md)

### Desktop form confirmed

The user opened **Developer → Configure Third-Party Inference** and confirmed that it offers **Gateway**. Authenticated local HTTP and native CLI inference have passed. The Desktop probe starts a separate ordinary-Windows mock instance and records its sanitized gateway log after the user closes the probe. Its first graphical validation is **Test connection** with the temporary loopback configuration, before **Apply Changes**. Model discovery and Desktop Code-tab traffic remain distinct evidence. [In-app configuration reference](https://claude.com/docs/third-party/claude-desktop/in-app-configuration)

The user supplied screenshots of the actual Desktop dialog and its successful **Test connection** result. The configured URL shown was `http://127.0.0.1:8787` with a static key. Desktop reported two discovered models and a one-token inference completion in 3 ms for `mock-claude-model`. The screenshot keeps the key masked. **PASS** for the Desktop connection and inference probe. A normal Code-tab turn and its native tools still require separate evidence.

## Phase 4C update (2026-12-05)

The user reports a successful ordinary Claude Desktop connection test at `http://127.0.0.1:8787`, Provider **Gateway**, static API key, model `mock-claude-model`: discovery found two models and the test completed a one-token inference in 3 ms. A subsequent `hi` conversation returned the deterministic `CC-01` mock banner and exposed client-supplied tool definitions. This confirms Desktop inference connectivity and tool-definition visibility only; no tool call/result cycle is yet evidenced. The user reports a Code-like tool set (Agent, Read, Write, Edit, Glob, Grep, Task operations) alongside MCP tool groups. The exact Desktop tab/mode is not independently evidenced by the available transcript: Code is the best fit for built-in coding tools, while Cowork/normal chat execution is unproven.

The ordinary probe log ends with `gateway stopped`, the stop helper returned success, and the current loopback listener check found no listener on port 8787. Its temporary state directory and token file no longer exist. The successful Desktop profile must therefore be preserved; restarting with fresh state requires the user to replace only its static key in the existing Gateway profile. The saved key was not read.

Native Desktop tools: NOT_TESTED. See the Phase 4C report for the prepared nonce fixture and next action.

## Phase 4C C02 native Write (2026-12-05)

The user reports Claude Desktop performed a Write request for `lab-disposable-write.txt`, call ID `call_lab_f0c2b71dc61ed9ea_0`, and its CC-04 continuation reported successful update. Independent Windows filesystem verification found the exact mock content with trailing newline; SHA-256: `f087933d85a07e4727613d84137315a8930c1073569392b804fc999bb0108e41`. This verifies native Write and continuation. The Desktop UI label “Edited” does not establish native Edit execution.

## Phase 4C evidence audit update (2026-12-05)

This section supersedes the earlier Phase 4C paragraphs above where they say native tools remain untested or the current gateway is stopped. The temporary probe did stop cleanly, but a separate persistent Phase 4C gateway has since handled Messages requests through about 02:29 on 2026-12-05. PID record 12628/port 8787 exists and no shutdown marker is present; the restricted Codex context cannot directly confirm the listener. This review did not restart it or inspect the saved key.

Current native evidence: C01 Read is PASS per user-reported screenshot, matching fixture hash, CC-04 and call `call_lab_f0c7f7b8ab8b48e7_0`; C02 Write is independently verified PASS with matching file content/hash and call `call_lab_f0c2b71dc61ed9ea_0`. C06 showed two native Reads in sequence, with call ID for the second only; gateway bodies are unavailable, and the historical final answer omitted the first result. The CC-08 mock continuation now returns both accepted results, with regression coverage. C04's proposed Write was stopped and the target is absent, but explicit Deny versus cancellation and CC-06 submission are unverified.

Project MCP discovery and request delivery are PASS at the UI level. The operation card was Blocked; no fixture audit file exists and no successful CC-10 result was observed. The reason for the block is unknown. See `../phase4c/NATIVE_EXECUTION_REPORT.md` for the exact isolated-workspace Manual-mode procedure and updated compatibility matrix. Native Edit and multiple independent Reads now have dedicated deterministic mock scenarios (CC-13 and CC-14), but still need actual Desktop execution.
