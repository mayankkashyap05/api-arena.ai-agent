# Phase 4G Remaining Blockers

Updated 2026-12-05. Detailed current evidence is in
`WINDOWS_ACCEPTANCE_REPORT.md` and `FINAL_DOWNSTREAM_READINESS.md`.

1. **Ordinary Windows tests pending.** Socket and protected-ACL operations are
   blocked in the Codex shell. A safe PowerShell command for A twice, B/C/E and
   F was supplied; Group F omits `ExecutionPolicy Bypass`.
2. **Gateway profile state missing.** No listener uses port 8787, and
   `%LOCALAPPDATA%\ArenaGateway-Phase4C` does not exist. Starting in that path
   would create replacement credentials that cannot be matched to the saved
   Desktop key. Do not do that without authorization.
3. **Native Desktop tests pending.** Current screen state is a historical CC-09
   block. New Read, Write, Edit, multiple Read, sequential Read, denial,
   cancellation, replay and isolation acceptance are not yet observed.
4. **MCP Desktop execution pending.** The prior client showed Blocked and no
   new server audit record has been produced.
5. **API Anything Desktop execution pending.** CLI/MCP Group C needs its pinned
   checkout and build; native Desktop still needs a disposable scoped server,
   its observed client schema and an owned loopback fixture request.
6. **Live remote refresh pending.** GitHub DNS/network access failed from this
   shell. Local `main` and `origin/main` are at the same verified merge SHA.
7. **Arena reasoning remains blocked.** No new supported, authorized transport
   evidence exists. Preserve `ARENA_UPSTREAM_BLOCKED`.
