# Standalone Windows/Codex acceptance handover

Branch: `arena/44fad694-api-arena-ai-agent`; baseline `d7f33db68e81ceeb5d69308ae1254b128a3e3819`. Final implementation commit: `9e13cb85d57ec3dbe5b8da90dbd38beac92ae1c5` (automated checks passed); see CI_EVIDENCE.md and `git rev-parse HEAD` after fetching this branch. Verify remote/local SHAs before work; preserve uncommitted local changes and private state. No bridge installation/login/proxy scripts may run. No real inference upstream exists.

1. Verify installed Python 3.11+ and PowerShell version; Node is optional for API Anything (>=22.13.0), not gateway runtime. Do not install browser dependencies.
2. Use commands in docs/CURRENT_STATUS.md from a reviewed local checkout. Use a fresh `%LOCALAPPDATA%\ArenaGateway-Phase9` for isolated acceptance or preserve existing state deliberately; never delete Phase4G evidence or rotate its tokens accidentally.
3. Run smoke tests, record effective port, configure existing Desktop Gateway/Static API key/Bearer with private client token. Record actual Desktop/Code build and model discovery. Never expose tokens in reports/screenshots. Do not bypass TLS, policy or permissions.
4. In a disposable workspace, create fresh Read nonce unknown to gateway; run CC-03 and verify result from bytes. CC-05: approve real Write, inspect tool identity and exact resulting bytes/hash. CC-13: prepare lab-edit-fixture.txt with EDIT_BEFORE, perform client-required Read, approve real Edit and compare hashes/EDIT_AFTER; never substitute Write.
5. CC-14: distinct lab-multi-read-a.txt and lab-multi-read-b.txt with separate nonces; verify two call IDs and both results. CC-08: first fixture contains NEXT_FIXTURE=answer, second lab-fixture-answer.txt contains fresh nonce; verify dependency and both results.
6. CC-06 denial: deny through normal UI and verify no mutation. Distinguish policy denial/error/cancel. CC-12: cancel active stream, verify cleanup/late-result rejection. Replay full transcript and confirm no new side effects. Test two independent conversations for result isolation.
7. Register ONLY project harmless fixture using windows/guides/mcp-fixtures.md. CC-09 exact client-discovered tool name/key answer: one structured request, normal approval, exactly one new local audit record, matching call ID and final fixture continuation. Compare invocation-count delta, not total audit lines. Preserve sanitized gateway lifecycle trace and MCP audit; historical two-invocation root cause is NOT established. Do not invoke unrelated connected MCPs.
8. API Anything: follow fixtures/local_api/run_integration.py and existing docs/phase4a instructions with pinned 0a2f1c362efb27bc5cc35dc770aff4bf464fbad7, isolated catalog, owned HTTP fixture only. Register project-scoped MCP, approve normally, correlate unique local HTTP response through native client into continuation. No existing unrestricted catalog, learning or account login.
9. Keep trace default-off normally. When investigating, use -TraceLifecycle only in protected state and sanitize before sharing; no raw prompts/content/credentials. Trace rotation is still a documented gap. Stop gracefully after acceptance.
10. Rollback: stop verified gateway, restore prior reviewed checkout and saved client configuration, start with original preserved StateDirectory/token files. Never restore uncertain pending operations by reissuing them.

Record actual results, hashes, tool IDs, audit deltas, permission decisions, and exact revision. Linux/CI tests are not proof of installed Desktop behavior. P11/P12 remain BLOCKED until provider authorization and contract are established.

## V10 worker-backed acceptance update (supersedes the lab-only selection above)

Verify the fetched branch and commit before local changes:

```powershell
git status --short
git branch --show-current
git rev-parse HEAD
git ls-remote origin refs/heads/arena/44fad694-api-arena-ai-agent
python --version
$PSVersionTable.PSVersion
```

Use the final PR HEAD and completed checks recorded on GitHub/CI_EVIDENCE.md; never assume this historical baseline is still HEAD. Keep existing state format and token files. For the previously established Windows state, use **the same** directory rather than creating one per update:

```powershell
$state = Join-Path $env:LOCALAPPDATA 'ArenaGateway-Phase4G' # only if this is YOUR existing state
.\windows\STOP-GATEWAY.ps1 -StateDirectory $state
.\windows\START-GATEWAY.ps1 -StateDirectory $state -Port 8788 -Upstream worker -TraceLifecycle
.\windows\TEST-GATEWAY.ps1 -StateDirectory $state
$port = (Get-Content (Join-Path $state 'gateway.port') -Raw).Trim()
$base = "http://127.0.0.1:$port"
$health = Invoke-RestMethod "$base/health" -MaximumRedirection 0
$health.upstream | Select-Object adapter,transport,state,available,worker_pid,is_mock,is_real_model,actual_reasoning
```

If that is not your existing state, substitute the directory you already use; for a first installation only, use `%LOCALAPPDATA%\ArenaGateway`. The launcher's new-install default is that stable external path; existing legacy repository state is detected/preserved, not migrated or deleted automatically. Always pass the same explicit StateDirectory to start/test/stop. Do not use -NewToken during software upgrades. No runtime pip or Node installation is required for the worker. The child is lazy: the smoke test sends the first inference; then worker_pid must be a distinct live Python process. `Get-CimInstance Win32_Process -Filter "ProcessId=$($health.upstream.worker_pid)"` may inspect executable/parent identity locally; do not use an HTTP-supplied PID to kill arbitrary processes.

Desktop retains Gateway / Static API key / Bearer; use the printed effective base URL, private **client** token and offered fixture model. Worker/lab models are not actual Claude/Arena. Preserve prior Desktop configuration before switching. Follow normal permissions and UI approvals; no browser login/proxy/security bypass.

Run acceptance items 4–8 above through `-Upstream worker`: native Edit (including prior Read), independent and sequential Reads, permission denial, exact MCP fixture and isolated pinned API Anything. For API Anything's worker fixture prompt use exactly **owned-api-anything-health**, with only the isolated local-fixture catalog and real call_operation schema registered. It requests only local-fixture/health; native client, not gateway, must execute it. Record the HTTP fixture's fresh nonce, MCP response, accepted result and final text. Optional pinned API Anything dependencies have known scanner findings; see V10_TRACE_AND_SECURITY.md before broader use. Do not use personal catalogs or browser learning.

Duplicate acceptance: start a fresh client conversation, issue one CC-09 instruction using the exact discovered fixture_value tool, approve once, and require exactly one new MCP audit line. Record emitted call ID, accepted result digest and correct final continuation. Replay the same full history/result and verify zero new operation/audit lines. Then issue an explicit new instruction after that history and confirm a new call is legitimate. The prior historical duplicate cause remains unproven.

Test two independent client conversations/session headers with identical arguments; IDs/results must not cross. A full-history replay without new results, a repeated result, or a pending-chain replay must not emit another operation. Lost responses are uncertain, not permission to retry. After gateway restart old result IDs are rejected; do not resend uncertain side effects as a new initial instruction.

Cancellation is deliberately **process-scoped**: cancel the active stream normally, verify worker exit and unavailable state, and verify late results fail. All worker sessions are invalidated. Then stop/start deliberately with the same state/tokens before another acceptance case; do not expect automatic worker reconnect or recovery. No safe resume of pending side effects exists.

For bounded trace acceptance only, set bounds before startup (no secrets):

```powershell
$env:GATEWAY_TRACE_MAX_BYTES = '4096'
$env:GATEWAY_TRACE_BACKUPS = '2'
# start -TraceLifecycle, run harmless requests, then inspect sizes only:
Get-ChildItem (Join-Path $state 'gateway-lifecycle.jsonl*') | Select-Object Name,Length
```

Expect active file plus at most two backups, each within bound after writes. Confirm ACLs locally, metadata-only records and no token/prompt/file content. Do not publish raw traces. Stop, remove these process environment overrides and restart without -TraceLifecycle for normal operation. Rotation can remove older numbered diagnostic files; keep historical acceptance evidence separately before reducing bounds.

Shutdown: STOP-GATEWAY with same state; verify the recorded gateway and owned worker exited without terminating unrelated listeners. For rollback stop gracefully, restore previous reviewed source/fixture profile and prior Desktop configuration, preserve the same protected credentials, and restart. Do not restore or reissue uncertain pending operations. Hosted CI is not proof of installed Windows/Desktop acceptance; record K as NOT_TESTED until this procedure actually runs on the user's machine. L/M remain BLOCKED.

V10 implementation/correction revision verified by completed CI: `5c4da8fc5be9cde8ac7ca59c3ef8d00716655e4d` ([run 47495250021](https://github.com/mayankkashyap05/api-arena.ai-agent/actions/runs/47495250021)). Fetch and verify the PR head, including subsequent evidence-only updates, before acceptance. Branch remains `arena/44fad694-api-arena-ai-agent`; PR #2 stays unmerged.
