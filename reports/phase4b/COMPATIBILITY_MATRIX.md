# Phase 4B/4C compatibility matrix

This matrix consolidates the current Windows and Claude Desktop evidence. “Native” means the client actually executed a supplied tool; schema visibility and mock request generation alone do not count. No actual Arena inference was performed.

| Feature | Implementation | Regression/portable tests | Ordinary Windows evidence | Claude Desktop evidence | Current status |
|---|---|---|---|---|---|
| Gateway startup/auth/token persistence | Implemented | Existing suite | Portable core 119/119 twice; protected token behavior passed in ordinary context | Connected to existing profile | PASS for tested environment |
| Model discovery | Implemented | Protocol suite | Prior Windows evidence | 2 models found; mock inference 3 ms | PASS |
| Anthropic Messages and streaming | Implemented | Existing protocol suite | Prior Windows groups; 5 expected SDK skips in Group B | Mock conversation successful | PASS for reported connection |
| Client tool discovery | Client supplied | Contract tests | N/A | Tool list visible | PASS for visibility only |
| Native Read C01 | Client-owned | Request contract | N/A | Screenshot, nonce/hash match, CC-04, call `call_lab_f0c7f7b8ab8b48e7_0` reported | PASS; no gateway body trace |
| Native Write C02 | Client-owned | Request contract | N/A | File content/hash verified; CC-04; call `call_lab_f0c2b71dc61ed9ea_0` | PASS |
| Native Edit C03 | Client-owned; CC-13 added | CC-13 schema/request regression | N/A | No actual Edit result yet | NOT_TESTED |
| Permission denial C04 | Client policy + error result | MCP and tool error contract coverage | N/A | Stopped UI; target absent; no CC-06 or explicit Deny evidence | PARTIAL |
| Two independent Reads C05 | Client-owned; CC-14 added | Two unique calls regression | N/A | Not run | NOT_TESTED |
| Sequential Read C06 | Client-owned; CC-08 final aggregation corrected | Dependency, call correlation, complete output regression | N/A | Both Reads displayed; second ID only; first acceptance not in logs; old final omitted first content | UI PASS; lifecycle audit PARTIAL |
| Tool-result continuation | Implemented | Success/error/replay/unknown/cancelled result contracts | Existing Windows tests | CC-04 proven for C01/C02; CC-08 observed | PARTIAL by scenario |
| MCP discovery | Project stdio fixture | Server list smoke | Local process initializes and lists tool | `mcp__phase4c-fixture__fixture_value` visible | PASS |
| MCP structured request | Mock request uses actual schema | CC-09 request regression | In-process test | Blocked operation card | PASS request delivery (UI) |
| MCP execution | Local fixture | Fixture handler tests | Stdio initialize/list smoke only | No audit record; operation Blocked | BLOCKED |
| MCP success continuation | CC-10 | 42/result regression | In-process test | No successful result/audit record | NOT_TESTED |
| MCP deny/block/error | CC-06 behavior | Deny, blocked, execution-error, no-retry tests | In-process only | Actual cause/result unknown | Regression PASS; native PARTIAL |
| Cancellation | Lifecycle support | Existing cancellation tests | Prior suite | CC-12 not run in this audit | NOT_TESTED natively |
| Sanitized lifecycle tracing | Optional, off by default | Privacy/disabled-by-default tests | Launcher change parsed/targeted checks pending | Not active; restart required | PREPARED |
| API Anything local HTTP fixture | Not yet configured | None | None | Visibility only; no invocation | NOT_TESTED |
| Official Arena inference API | Excluded | Source/config restriction | No invocation | No invocation | NOT USED |
| Actual Arena inference | Not available in this test path | — | — | — | BLOCKED / NOT PERFORMED |

## Windows regression reconciliation

The ordinary PowerShell portable core runs collected 119 tests and passed all 119 twice, with 0 errors, failures or skips. The earlier Codex-restricted run collected 119 with 63 passed, 54 socket errors and 2 ACL errors. These blockers are resolved in the ordinary Windows context; the restricted Codex context remains unable to provide equivalent socket/DACL access. This turn did not rerun the full suite. See `WINDOWS_TEST_RESULTS.md` for earlier detailed protocol-group counts and the five expected Group B skips.

## Lifecycle evidence limitation

Existing gateway logs record sanitized request paths, status and timing only. They do not contain message structure, client headers, schemas, session IDs, tool-call IDs or result blocks. Optional lifecycle tracing is implemented but disabled in the currently running gateway. Enabling it requires one coordinated restart using the existing persistent token directory.
