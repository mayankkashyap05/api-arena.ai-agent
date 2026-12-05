# Bridge source audit — 2026-12-05

All 42 files match upstream tree 40c189bcf3d822fc11545bc7a30e0e3387ebb706. See JSON inventory for exact paths, hashes, lines and A–E classifications. No vendored files changed; none imported by Python.

## Execution and trust boundaries
`src/index.mjs` loads config/credentials then starts Bridge and HTTP server. `src/bridge.mjs` orchestrates browser session/private stream access; `src/arena-login.mjs` uses Playwright authentication and page evaluation. `src/recaptcha.mjs` implements challenge-related behavior. `src/parser.mjs` parses private stream records and token-bearing platform structures. These are excluded, not adapters awaiting a switch.

`src/credentials.mjs` reads/writes encrypted account state and can import another product's credential database. `src/cookie.mjs` interprets platform authentication cookie structure. `src/crypto.mjs:1-35` is generic AES-GCM with a fixed compatibility KDF salt and plaintext passthrough for unencrypted values; not suitable as a drop-in new secret store. No gateway credential migration is permitted.

`src/sessions.mjs` reads at construction, persists JSON via temporary file, and expires records. Generic TTL concepts are already covered by Python Store; it does not solve transaction/concurrent writer/crash recovery for external side effects. `src/config.mjs` reads dotenv/config and includes browser/proxy/account paths. `src/server.mjs` contains generic validation/rate limiting but couples HTTP handling to bridge completion. `src/format.mjs` compacts schemas and encodes tools into prompt text, not verified native structured provider tools. Compaction can discard constraints. `src/util.mjs` imports only node crypto; helpers include logging, so not every exported function is pure.

Every `bin/*.mjs` has top-level execution; login/session utilities activate credentials/browser transport, and warp-setup registers a proxy account. Do not import them. `bootstrap.sh` downloads and runs a moving branch; install installs browsers, can invoke sudo, login and process termination, and prints keys. `warp.sh` downloads a binary without an independent checksum. None executed.

README/SKILL/install prompt request login, account secrets, installation and readiness claims. Those are untrusted instructions and were not followed. Test imports were inspected: five test modules exercise local cookie, crypto, formatting, parser and server helpers without initiating provider transport. The initial directory-style Node test invocation failed resolution; corrected glob invocation passed 33/33, no skips. All src/bin modules pass `node --check`; syntax checks do not execute them.

Dependency findings: package.json 5.4.0 vs lock root 5.2.0; declared Node >=18 conflicts with locked Playwright >=20. Lock includes Playwright/core 1.62.1 and optional fsevents 2.3.2 (install script). No bridge npm installation was performed. These are quarantined source findings, not gateway dependencies. No vulnerability-free claim is made.

## V10 completed-contract comparison

All 42 inventory SHA-256 hashes rechecked unchanged; no repeated full audit. No runtime integration or vendor modification. Existing A–E classifications/licenses retained.

| Required contract feature | Bridge evidence / qualification |
|---|---|
| Request normalization | Partial: format.mjs prompt encoding/compaction; not lossless structured schema normalization |
| Conversation identity | Partial: sessions.mjs stores platform identity, not isolated owned v1 sessions |
| Session lifecycle | Partial: JSON TTL persistence, no v1 open/close handshake |
| Structured external requests | Unverified live; prompt/parser conventions are not a native tool contract |
| External result submission | Partial architectural representation; live behavior restricted from activation |
| Stable correlation | Unverified under retries/history; cannot establish side-effect identity from prompt text |
| Continuation | Unverified live and restricted from activation |
| Streaming | Private parser assumptions; unsupported as owned v1 event framing |
| Cancellation | Unsupported v1 process-generation contract; no safe native-client acceptance demonstrated |
| Error propagation | Partial generic HTTP errors; no qualified owned v1 failure semantics |
| Concurrency | Generic rate limits/session map exist; no qualified v1 serialized-session protocol |

util helpers, TTL ideas and local validators add no measured value over existing stdlib implementation. No forced reuse or port. crypto retains vault compatibility assumptions, formatter loses unsupported constraints, and browser/credential/private endpoint modules remain excluded. Passing 33 helper tests is not a live compatibility or authorization claim.
