# Windows and gateway corrections

| ID | Reproduced behavior | Correction and evidence |
|---|---|---|
| W-01 | The unchanged reader rejects a file written by its own helper on Windows because POSIX mode bits show group or other access. | Query the Windows DACL on the opened file and verify a protected ACL restricted to the owner. The writer checks a blank temporary file before storing a token and publishes by rename. The Windows sandbox retained inherited rules when asked to apply protection, so secure creation and empty-file round-trip are blocked. Refusal of an inherited ACL passed. Unix mode checks remain. |
| W-02 | The original stop script matched the word `gateway` in process command lines and used `Stop-Process`. CIM access also failed in the sandbox. | Compare PID, process creation time, executable path and instance readiness. The verified instance monitors a dedicated stop marker. PowerShell 5.1 regressions passed for foreign process refusal, dead PID cleanup and graceful exit. |
| W-03 | Code inspection found that headerless result lookup searched explicit sessions as a fallback. | Removed fallback. Result intake matches authenticated credential, protocol and model. Headerless Anthropic intake additionally verifies the full transcript prefix and the assistant's call name and arguments. Tests passed for altered transcripts, different credentials, duplicate IDs in concurrent transcripts, replay and process restart. |
| W-04 | Direct raw sockets and HTTP clients hit WinError 10013 on loopback even when bind succeeded. | Captured actual process evidence. The audit hook used by the gateway probe rejects non-loopback connections in that Python process. No packet capture or client-wide egress guarantee. |
| W-05 | Startup used a listener query unavailable to this sandbox and printed success after a fixed delay. | Port probing now tests an exclusive loopback bind. The launcher waits for its own readiness marker. On PowerShell 5.1 an occupied port selected the next port in a spaced path, then token setup refused to write under inherited ACLs. The smoke script uses a bounded HTTP read and PowerShell 5.1 basic parsing. |
| W-06 | The old manifest verifies 77 of 122 baseline files outside the historical snapshot. | The release packager hashes every payload member, writes a manifest, and creates a ZIP digest sidecar. Independent extraction verification checked 98 payload hashes and the sidecar. |
| W-07 | The gateway built upstream requests with blank result tool names, and the lab treated all historical Anthropic results as current. The handover's nonce and Write paths differed from the actual paths. | Use the registered tool name for accepted results, separate current results from replayed history, and construct one upstream request per inference turn. The lab's sequential scenario selects a second native Read from the first fixture result. Test fixtures and prompts are recorded in the Desktop report. |
| W-08 | Both mock adapters retained cancellation events by turn ID indefinitely. The grouped runner included the official MCP SDK test in the portable group, where it stalled. | Streaming shares the request's cancellation event with the active-turn registry. The core group now uses stdlib MCP tests and the SDK case runs in a bounded subprocess in group E. Test timing reports elapsed durations. |

## Execution-context recovery

| ID | Observed cause | Change or resolution |
|---|---|---|
| R-01 | Codex AppContainer denied loopback TCP even in a standalone listener test. Ordinary PowerShell passed with the same Python and Windows user. | Built a bounded diagnostic and moved the authorized validation runs to the user's ordinary PowerShell terminal. |
| R-02 | Win32 and .NET DACL operations appeared successful inside AppContainer but left inherited entries. Ordinary PowerShell set verified owner-only ACLs in the project, TEMP, and LOCALAPPDATA. | Kept owner-only validation intact. Added opt-in `-StateDirectory` to the Windows scripts. |
| R-03 | The official MCP SDK probe stalled before its coroutine ran. Windows asyncio was blocked constructing its TCP socket pair. | Added an instrumented standalone probe with independent socket-pair, asyncio and SDK stages. |
| R-04 | The launcher child could inherit the validation harness's capture handle, so the first ordinary validation could not remove the temporary stderr file. | Keep captures until STOP finishes. Verified the capture lifetime with a benign detached child. |
| R-05 | The Windows smoke script interpolated the recorded port without validating it and allowed automatic redirects. | Require a numeric TCP port before building the URL and turn off redirects. Validated rejection of a malformed port without sending a request. |

## Ordinary transport and native client findings

A live ordinary Windows suite exposed WinError 10053 when a saturated listener closed a connection with an intended HTTP 503. The first bounded-drain patch yielded one passing and one failing core run. The current patch reads a bounded prefix before sending the rejection and uses a bounded half-close and drain afterward. Targeted verification is separate from full core regression.

The noninteractive client advertised no Write tool. The mock now also recognizes declaration shapes that use Edit with a string replacement or an array of edit operations, while preserving its existing file-writing fixture. That code path requires a live client-provided schema and approval before it contributes native Write evidence.

The second overload correction passed all three targeted ordinary Windows attempts. Compiled and exercised the supported single and array Edit argument shapes in-process. End-to-end file creation and denial remain separate pending checks.
