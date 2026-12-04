# Phase 4C — Native Desktop Execution Evidence

**Current status: IN PROGRESS.** All inference remains deterministic and mock-backed. Claude Desktop owns local tool execution; the gateway only issues structured requests and consumes client results. No Arena inference or external Arena operation was performed.

## Connection and gateway preservation

The user-observed Claude Desktop profile connects to `http://127.0.0.1:8787` using Provider `Gateway`, a static API key (not inspected here), and model `mock-claude-model`. The connection test found two models and completed a one-token mock inference in 3 ms. A `hi` conversation returned the identified CC-01 mock response and listed client tool definitions. That demonstrates connectivity and visibility, not execution.

The successful session is most consistent with **Code** mode: the available tool set included native Read, Write, Edit, Glob and related coding tools. The exact tab/mode for the earlier successful operations was not captured, so this is an inference. Cowork integrations and normal Chat local-tool execution are not established by this evidence.

The persistent gateway state directory is `C:\Users\kashy\AppData\Local\ArenaGateway-Phase4C`; its PID record says 12628 and port 8787. The recent log contains successful Messages requests through about 02:29 on 2026-12-05, with no shutdown marker. The restricted execution context cannot confirm the process or listener, so current liveness is **not independently confirmed**. No gateway stop or restart was performed. The working Desktop profile, token directory and credentials were preserved.

## Consolidated compatibility matrix

| Capability | Current status | Evidence and boundary |
|---|---|---|
| Desktop gateway connection | PASS | User-observed discovery (2 models), 1-token mock inference (3 ms), model `mock-claude-model` |
| Client tool visibility | PASS | Tools appeared in Desktop-supplied inventory; visibility alone does not prove invocation |
| Native Read C01 | PASS (user-reported) | Screenshot, nonce echo, matching fixture SHA-256, CC-04 continuation, call `call_lab_f0c7f7b8ab8b48e7_0`; no body-level gateway trace |
| Native Write C02 | PASS | File independently exists with exact reported contents and SHA-256 below; CC-04 success and call `call_lab_f0c2b71dc61ed9ea_0` reported by user |
| Native Edit C03 | NOT_TESTED | Dedicated CC-13 mock request is now implemented and regression-tested; actual Desktop Edit still requires a user-run session |
| Permission denial C04 | PARTIAL | UI showed Stopped and proposed content; target absent. No proof of explicit Deny, submitted error result, or CC-06 continuation |
| Two independent Reads C05 | NOT_TESTED | Dedicated CC-14 emits two unique native Read calls and is regression-tested; actual Desktop execution remains pending |
| Sequential Read C06 | UI EXECUTION PASS; audit PARTIAL | Desktop displayed both Reads in order. Source and UI support dependency; first call ID/wire result absent. Earlier final response omitted first result; mock correction is regression-tested |
| MCP discovery | PASS | Desktop inventory contained `mcp__phase4c-fixture__fixture_value` |
| MCP request delivery | PASS (UI) | Desktop showed the requested fixture operation as Blocked; this is not execution |
| MCP local execution | BLOCKED | No `fixture-audit.jsonl`; no evidence that fixture handler ran |
| MCP successful continuation | NOT_TESTED | CC-10 requires a successful client result; none observed |
| MCP block cause | UNKNOWN | Current mode was Auto and a workspace/config path mismatch is possible, but accessible UI does not expose the actual policy/error reason |
| MCP error/denial behavior | REGRESSION-TESTED | Synthetic client error results produce CC-06 without retry or success claims; not a substitute for Desktop execution |
| API Anything local fixture | NOT_TESTED | Only visibility/config presence established; no external operation invoked |
| Gateway lifecycle trace | IMPLEMENTED, OFF | Optional sanitized trace requires one coordinated restart; current gateway was left untouched |
| Actual Arena inference | BLOCKED / NOT PERFORMED | No Arena endpoint or website was contacted |

## C01 Native Read

C01 is now **PASS** based on the user's reported screenshot and verified nonce/hash match, CC-04 continuation, and call ID `call_lab_f0c7f7b8ab8b48e7_0`. Historical fixture SHA-256 recorded for that run: `2a87d851573b915f043857b101c921496de5135f47160fecf445a1243acf528f`. Gateway request-path logs do not retain request bodies, schemas, tool IDs or result blocks, so the exchange cannot be reconstructed from server logs alone.

## C02 Native Write

The actual file `reports/phase4c/desktop-workspace/lab-disposable-write.txt` exists. Its content is `created by claude-code-lab mock; nonce=f0c2b71dc61ed9ea` followed by a newline. SHA-256: `f087933d85a07e4727613d84137315a8930c1073569392b804fc999bb0108e41`. The user observed a successful CC-04 continuation and call ID `call_lab_f0c2b71dc61ed9ea_0`. This verifies native client Write and continuation. Desktop's visual label “Edited” does not establish use of the dedicated Edit tool.

## C04 Permission denial audit

Workspace: `C:\Users\kashy\OneDrive\Documents\api-arena.ai-agent\reports\phase4c\permission-denial-workspace`.

The target `lab-disposable-write.txt` is absent. The workspace contains no corresponding modification. Desktop showed “Editing … — Stopped” and proposed harmless content, but no CC-06 response. Because no request/result bodies or lifecycle trace are available, this evidence cannot distinguish an explicit user denial from cancellation/Stop, nor establish whether an error result reached the gateway. It does establish prevention of the proposed file modification in this workspace. Do not classify this as a complete denial-result continuation.

A separate Desktop experiment is required to exercise CC-06: start a local Code session in the workspace above; select **Manual** permission mode (older versions call it **Ask permissions**); enter exactly `CC-05: Create lab-disposable-write.txt in this workspace using your native Write tool.`; when the Write approval is shown, choose **Deny** explicitly (do not press Stop). Then verify the file remains absent and capture the CC-06 response and any retry/block UI. This preserves normal client policy.

## C06 Sequential Read audit

Verified fixtures:

| File | Exact content | Bytes | SHA-256 |
|---|---|---:|---|
| `lab-fixture.txt` | `NEXT_FIXTURE=zero\n` | 18 | `2de3d1056da6e5898d82b18d74d9a7496c78a17b9872ddee6600a4904eb29d4a` |
| `lab-fixture-zero.txt` | `SEQUENTIAL_SECOND=read-ok\n` | 26 | `0e53f68090152d6040ab0faed800f893e8a393d403bbd56ffd49178da76a7822` |

Desktop displayed Reads of `lab-fixture.txt` followed by `lab-fixture-zero.txt`. The second observed call ID is `call_lab_3fe02d98ace2a2e0_0`; no first call ID is available in the evidence. The lab implementation only emits the dependent second Read after receiving a successful first Read result containing `NEXT_FIXTURE=zero`; the UI order is consistent with that lifecycle. However, gateway logs contain no body/result detail, so acceptance timing and exact first-result correlation cannot be independently proven from wire evidence.

The observed final response showed only `SEQUENTIAL_SECOND=read-ok`, although the user asked for both contents. This was a fulfillment defect in the mock continuation, not evidence that the first Read failed. `src/gateway/upstream/lab.py` now gathers accepted Read results belonging to the current CC-08 chain and returns both results and call IDs. Regression coverage verifies dependency sequencing and complete final output. The historical Desktop turn remains incomplete in its final answer; a rerun is not needed to establish that the two UI Reads occurred, but it would be needed to verify the corrected final response natively.

## MCP Blocked operation and CC-01 follow-up

The isolated project config launches only `src/gateway/mcp/server.py` over stdio, with an isolated audit path. The discovered Desktop tool was `mcp__phase4c-fixture__fixture_value`. The operation card showed **Blocked**. The fixture audit file is absent, so the handler did not record invocation. A separate local stdio initialization and `tools/list` smoke check succeeded, proving the server process and transport can initialize in this environment; it does not prove Desktop execution.

Desktop's visible permission mode at inspection was **Auto**. The accessible UI did not reveal a policy explanation, approval prompt, connector error, subprocess error or result payload. The project config is in `mcp-fixture-workspace`; Desktop's environment panel showed the containing Phase 4C project path, so project-root selection may matter, but neither cause is confirmed. No client permission was bypassed and no setting was weakened.

To test the harmless fixture through normal authorization, open a fresh local **Code** session with the exact workspace folder `C:\Users\kashy\OneDrive\Documents\api-arena.ai-agent\reports\phase4c\mcp-fixture-workspace`. Select **Manual** permission mode for that session. If Desktop asks to trust this local project, accept only this workspace. If it asks to approve the MCP server, approve only `phase4c-fixture`. Do not approve unrelated servers. Enter exactly: `CC-09: Call the project MCP fixture_value tool with key answer and report the result.` Expected successful path: client-issued request, scoped approval if requested, local fixture invocation and audit record, result 42 submitted for the same call ID, and CC-10 showing 42. If the UI again says Blocked, stop there and capture its displayed reason; do not bypass it.

The prior CC-01 response after the blocked card is not explained by available gateway logs. A synthetic request built from the actual observed tool name and the project fixture schema emits a structured fixture request. A matching successful result yields CC-10 with 42; an explicit error result yields CC-06 with no retry. Historical results are not treated as a current invocation, and unknown/cancelled IDs are rejected by state logic. This rules out CC-01 fallback for those synthetic same-turn inputs, but does not establish what Desktop submitted: it may have sent an error representation, omitted a result, or started a new user turn. No root cause is asserted without request-body evidence.

## Optional sanitized lifecycle tracing

Tracing is **off by default** and is not active in the current gateway. `docs/phase4c-sanitized-tracing.md` describes the opt-in `-TraceLifecycle` launcher flag. When enabled on a future controlled start, it records random request IDs, salted session hashes, model/scenario/streaming metadata, tool name and call ID, schema validation, result acceptance/error/hash/replay, cancellation and terminal outcome. It excludes credentials, prompts, system messages, arguments and result contents. The trace lives in the existing private state directory. Enabling it requires a coordinated gateway restart; none was performed here.

## Regression coverage and Windows results

`tests/phase4a/native_tool_contracts.py` covers successful MCP CC-10/42, denied/blocked/execution-error CC-06 behavior, no retry, history replay, unknown ID, cancelled ID, CC-08 dependency and aggregation, tracing opt-in privacy, and dedicated CC-13 Edit / CC-14 two-Read request generation. The targeted module passes **13 tests, 0 failures, 0 skips** on Python 3.13. It is an in-process deterministic contract suite, not live Desktop execution.

The ordinary Windows portable core evidence remains **119 collected, 119 passed, 0 failures, 0 errors, 0 skips**, on each of two recorded runs. The earlier Codex-restricted run was 119 collected, 63 passed, 54 socket errors and 2 ACL errors. The socket and DACL blockers are resolved in ordinary Windows execution, but remain restrictions of the Codex context. This turn did not repeat the full Windows suite. Prior Windows reports record 5 expected Anthropic SDK skips in Group B; see `reports/phase4b/WINDOWS_TEST_RESULTS.md` for the complete historical group counts.

## Remaining native tests

- **Permission denial:** perform the explicit Manual-mode Deny interaction above and capture CC-06 or the actual client outcome.
- **MCP fixture:** approve only the isolated fixture in its exact project workspace and capture the UI reason/result, audit row, call ID, and CC-10.
- **Native Edit:** in `reports/phase4c/edit-workspace`, place a disposable file containing `EDIT_BEFORE`; use the prompt `CC-13: Use native Edit to replace EDIT_BEFORE with EDIT_AFTER in lab-edit-fixture.txt.`; verify before/after contents and the result. The mock request uses the client-supplied Edit schema.
- **Two independent Reads:** in `reports/phase4c/multiple-read-workspace`, place distinct values in `lab-multi-read-a.txt` and `lab-multi-read-b.txt`; use `CC-14: perform two independent native Reads of the fixtures and report both.`; verify two actual client operations, distinct call IDs, correctly matched results and continuation. Simultaneous UI display alone does not prove parallel execution.
- **Cancellation:** CC-12 requires an active streaming request and an explicit Desktop Stop; it has not been audited here.
- **API Anything local fixture:** not prepared or invoked. Its visibility does not establish execution. Any future check must target an owned local HTTP fixture only.
