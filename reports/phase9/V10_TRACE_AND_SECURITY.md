# V10 tracing and practical supply-chain review

## Bounded traces — implemented

Default off. Maximum 1 MiB active file + two backups (at most 3 MiB retained). Bounds configurable through GATEWAY_TRACE_MAX_BYTES (512–67108864) and GATEWAY_TRACE_BACKUPS (0–8). Rotation and writes share a per-path lock across tracer instances/threads in the gateway process. Do not run two gateway processes writing the same trace path; existing launcher state locking is the supported single-writer boundary. Oversized records are dropped, never split beyond the bound. Rotation overwrites only the bounded numbered backups. On the next write, retention reduction removes only recognized numbered backups (.1 through .8) outside the configured count or above the new size limit. Symlinks or permissive/nonregular files fail closed rather than being deleted.

Unix parent must be private; files created 0600 and existing permissive/nonregular/symlink trace files rejected. Windows new files get owner-only DACLs verified through the existing Win32 helper; launchers protect the runtime directory. Trace failures disable tracing without changing inference success. Sensitive-looking/invalid identifier values are hashed rather than truncated into logs; message bodies, prompts and argument fields are not accepted. Unknown tool_count input is safely ignored. Salted session hashes and result digests are retained, not raw private content. No runtime trace is published.

Tests: real concurrent threads with three tracer instances force rotation and verify JSON integrity, each file bound, Unix mode and absence of supplied sensitive metadata. Existing trace allowlist/default-off tests remain mandatory. Inference and IPC tests do not depend on trace availability. This is not a multi-process log service.

## Dependencies and security checks

Runtime gateway + worker: Python 3.11+ standard library, zero PyPI/Node dependencies. New subprocess uses a fixed module, no shell and no HTTP-configurable command. Child environment excludes gateway/admin/account/proxy credentials, user site packages and unsafe Python cwd startup path. Original no-shell/eval/outbound-network tests retained with a narrow documented Popen exception.

Python development requirements stay pinned anthropic==2.17.0/openai==3.63.0; MCP SDK remains test-only. pip-audit 2.10.1 queried available PyPI advisories. Initial environment pip 23.0.1/setuptools 66.1.1 had 21 advisory entries (some repeated IDs); upgraded local tooling to pip 26.3/setuptools 84.2.1 and reran: no known findings. This does NOT certify Python/OS or dependencies absent from this environment. See V10_DEPENDENCY_SECURITY.json for exact installed inventory and IDs.

Optional API Anything remains pinned to 0a2f1c362efb27bc5cc35dc770aff4bf464fbad7. npm audit reports three vulnerable transitive package entries: cross-spawn CRITICAL, @hono/node-server MODERATE, hono MODERATE. Upstream fixes are reported available. The pin was NOT silently changed, and the checkout is NOT packaged or a gateway runtime dependency. Test scope stays owned loopback + isolated catalog + --no-learn; that reduces exposure, not remediation of vulnerabilities. Maintainer should qualify a patched pinned upstream before using this optional tool with untrusted inputs or broader catalogs. No `npm audit fix` or account/browser activity performed.

Quarantined bridge lock-only npm audit: zero reported known findings; no package installation or account-access execution. The package.json/lock version and engine discrepancies remain reported. Scanner success does not authorize runtime reuse.

GitHub Actions refs resolved using GitHub API and pinned to immutable commits: checkout 11d5960a326750d5838078e36cf38b85af677262, setup-python a26af69be951a213d495a4c3e4e4022e16d87065, setup-node 49933ea5288caeca8642d1e84afbd3f7d6820020, upload-artifact ea165f8d65b6e75b540449e92b4886f43607fa02. Existing least-privilege contents:read retained. Node20 action deprecation remains a maintenance issue; action transitive code/hosted images not exhaustively audited. API Anything installation now disables lifecycle scripts and explicitly runs only the reviewed TypeScript build.

Gateway MIT notices preserved; bridge MIT notice untouched and excluded from active runtime/package. API Anything remains external MIT test source; SDK license metadata remains in development environment. Package scanners are not a full license or vulnerability attestation. No production dependency added. No real inference transport activated.
