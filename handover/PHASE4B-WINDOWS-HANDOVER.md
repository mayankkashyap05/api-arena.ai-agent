# Phase 4B — Windows deployment & native Claude Desktop validation: handover

**Read this once, top to bottom, before touching your machine.** Everything here is
derived from the scripts and code actually in `arena-phase4a-gateway-lab.zip`. No step was
simulated on Windows; nothing below is reported as passed until *you* run it.

- Gateway upstream: **mock only** (`claude-code-lab`). Every reply starts with
  `[claude-code-lab deterministic mock (not Claude, not Arena)]`.
- No external provider, no Arena website, no tunnels, no real credentials.
- Do not change system-wide execution policy, firewall rules, or TLS settings.

---

## 1. The archive (exact identity)

| Item | Value |
|---|---|
| File | `arena-phase4a-gateway-lab.zip` |
| SHA-256 | printed in the chat message that delivered this package **and** in `SHA256SUMS-phase4a.txt` shipped beside the zip |
| Contents | `src/`, `tests/phase4a/`, `windows/`, `docs/`, `reports/phase4a/`, `handover/`, `SHA256SUMS` |

Verify on Windows (exact command, §4 step 2):

```powershell
Get-FileHash .\arena-phase4a-gateway-lab.zip -Algorithm SHA256
```

The `Hash` value must equal the SHA-256 above, character for character.

> An archive cannot contain its own final hash (writing it in would change the hash), so
> the authoritative value is this file and `SHA256SUMS-phase4a.txt` shipped beside the zip.

---

## 2. What is verified, and what is not

| Area | Level | Note |
|---|---|---|
| Gateway protocol surface (Messages/Chat/Responses, SSE grammar) | **VERIFIED_RUNTIME** (Linux, Python 3.13) | group A |
| Official Python SDKs (anthropic 2.17.0, openai 3.63.0) | **VERIFIED_RUNTIME** | group B |
| Fixture MCP server + official MCP SDK 2.3.0 client | **VERIFIED_RUNTIME** | groups A/E |
| Claude Code CLI 2.1.197 against the mock (Linux) | **VERIFIED_RUNTIME**, 9 PASS / 3 NOT_TESTED | `reports/phase4a/cc-cli-results.json` |
| Windows PowerShell scripts | **VERIFIED_SOURCE only** (static) | never executed on Windows |
| Claude Desktop "Configure Third-Party Inference" UI | **VERIFIED_DOCUMENTATION only** | field labels go stale between builds |
| Native Claude Desktop tool tests CC-D01…CC-D16 | **NOT_TESTED** | this is what Phase 4B executes |

### How outbound access was restricted in Phase 4A — and its limits

Two independent mechanisms were used, and neither is OS-level enforcement:

1. **Python audit hook** (in-process): `sys.addaudithook` records every
   `socket.connect` whose destination is not loopback. It *observes*; it does not block.
2. **Node preload for the CLI** (`NODE_OPTIONS=--require netblock.js`): patches
   `net.Socket.prototype.connect` to throw on any non-loopback destination. This blocks
   Node's `net`/`http(s)` stack **inside that process tree only**. Native binaries,
   renamed/ffi sockets, or a different runtime would bypass it.

There was **no** Windows Firewall rule, no network namespace, no container egress policy,
and no OS-level packet filtering. Do **not** describe Phase 4A as "network-isolated".
The stronger claim that *is* supportable: the gateway process itself has no outbound
socket capability in its source (asserted by `tests/phase4a/security.py`), and every
request it received came from loopback.

For Phase 4B on Windows the honest equivalent is: the gateway binds `127.0.0.1` only, and
the only client is your local Claude Desktop. If you want OS-level assurance, that is a
separate, explicit step *you* choose (e.g. run it with the network adapter disabled and
the mock still works). It is not required for the tests below.

---

## 3. Known session limitation (shared stateless bucket)

`state.Store` correlates tool results by **call id**. If a client sends the documented
`x-claude-code-session-id` header, calls are scoped to that session. If it does **not**,
calls land in one shared `"__stateless__"` bucket and are matched by call id alone.

* **Is it safe for one local user running one test client?** Yes, practically: you have a
  single client, a single gateway, and the mock generates call ids containing a fresh
  random nonce per turn (`call_lab_<nonce10>_<i>`), so collisions within a turn are
  impossible and across turns require the same 40-bit prefix to repeat — vanishingly
  unlikely for one user.
* **What is *not* guaranteed:** two header-less clients running concurrently (e.g. Claude
  Desktop + a CLI session at the same time) could, in principle, submit a result for a
  call id they did not originate, and the bucket would accept it. Random ids **reduce**
  the chance; they do **not** provide an isolation guarantee. Do not claim otherwise.
* **Recommended correction for multi-client isolation:** require or mint a session
  identity the client cannot forge — e.g. an `x-claude-code-session-id` (already honoured)
  or a per-connection session token issued at conversation start and required on every
  follow-up; scope every call lookup strictly to that identity and reject cross-bucket
  matches. That is a Phase 4B+ change, **not** a prerequisite for the single-client
  Windows mock test.

---

## 4. Exact Windows setup (commands only, in order)

Paths are shown for `C:\Phase4B`. **If your path has spaces, always quote it**
(`"C:\My Folder\Phase4B"`). All commands are meant for **Windows PowerShell 5.1**
(the default); no system-wide policy change is needed — the per-command
`-ExecutionPolicy Bypass` applies to that one process only.

### Step 1 — verify Python (3.11+)

```powershell
python --version
python -c "import sys; print(sys.executable)"
```

Pass: version is **3.11 or newer** and the path prints. If `python` is the Microsoft Store
stub, install Python 3.12 from python.org and reopen the shell. The gateway is
**stdlib-only**; no `pip install` is required for the mandatory tests.

### Step 2 — verify the archive checksum

```powershell
$zip = "C:\Downloads\arena-phase4a-gateway-lab.zip"
(Get-FileHash -Path $zip -Algorithm SHA256).Hash
```

Pass: equals the SHA-256 delivered with this package (compare case-insensitively).

### Step 3 — extract

```powershell
$root = "C:\Phase4B"
New-Item -ItemType Directory -Force -Path $root | Out-Null
Expand-Archive -Path $zip -DestinationPath $root -Force
```

### Step 4 — locate the project directory

```powershell
cd $root
Get-ChildItem -Name
Test-Path .\windows\START-GATEWAY.ps1
Test-Path .\scripts\run-tests.py
```

Pass: both `Test-Path` lines return `True`. If they return `False`, the archive was
extracted one level too shallow; the project root is the folder containing `windows\`
and `scripts\`. For a spaced path:

```powershell
cd "C:\My Folder\Phase4B"
```

### Step 5 — run the mandatory portable tests

```powershell
cd "C:\Phase4B"
python .\scripts\run-tests.py --groups A --repeat 1
```

Pass: `PASS: 117 tests, 0 failures, 0 errors`. (Core group needs no third-party packages.)
Optional, only if you have installed them: `--groups ABE`.

### Step 6 — start the gateway

```powershell
cd "C:\Phase4B"
powershell -ExecutionPolicy Bypass -File .\windows\START-GATEWAY.ps1
```

It prints `Base URL`, `Token`, `Admin`, `PID`, `Logs`. **Note the Base URL** — if 8787 was
busy it will say `Port 8787 busy; using 8788 instead.` and the base URL reflects the real
port. The chosen port is saved to `state\gateway.port`, so later steps do not guess.

Pass: it prints `Gateway lab started (MOCK upstream: lab — not Claude, not Arena)`.
Re-running later **reuses the same token** (stable client configs); add `-NewToken` to
rotate. Other valid switches (exactly these): `-Port <int>`, `-Upstream lab|mock|none`.

### Step 7 — obtain the generated token

```powershell
$token = (Get-Content .\state\gateway-token.txt -Raw).Trim()
$port  = (Get-Content .\state\gateway.port -Raw).Trim()
"token length: $($token.Length)"; "port: $port"
```

Pass: token length ≥ 32 and a numeric port. The token is in a file with an owner-only ACL;
it is **never** passed on a command line.

### Step 8 — test the health endpoint

```powershell
curl.exe -s "http://127.0.0.1:$port/health"
```

(`curl.exe` exists on Windows 10/11. `Invoke-RestMethod` works too.)
Pass: JSON with `"ok": true`, `"is_mock": true`, `"is_real_model": false`.

### Step 9 — authenticated Anthropic Messages request

```powershell
$body = '{"model":"lab-mock-claude","max_tokens":64,"messages":[{"role":"user","content":"hello"}]}'
curl.exe -s -X POST "http://127.0.0.1:$port/v1/messages" `
  -H "Content-Type: application/json" -H "Authorization: Bearer $token" -d $body
```

Pass: JSON whose text contains `[claude-code-lab deterministic mock (not Claude, not Arena)] CC-01`.

### Step 10 — incremental SSE streaming

```powershell
$sbody = '{"model":"lab-mock-claude","max_tokens":64,"stream":true,"messages":[{"role":"user","content":"stream please"}]}'
curl.exe -s -N -X POST "http://127.0.0.1:$port/v1/messages" `
  -H "Content-Type: application/json" -H "Authorization: Bearer $token" -d $sbody
```

Pass: you see `event: message_start` … several `content_block_delta` lines …
`event: message_stop`. (`-N` disables curl buffering so deltas appear live.)

### Step 11 — stop the gateway

```powershell
powershell -ExecutionPolicy Bypass -File .\windows\STOP-GATEWAY.ps1
```

Pass: `Gateway stopped.`

### Step 12 — restart the gateway

```powershell
powershell -ExecutionPolicy Bypass -File .\windows\START-GATEWAY.ps1
```

Pass: `Reusing existing token …` and a new PID. Re-read the port (it may differ if another
process grabbed the old one):

```powershell
$port = (Get-Content .\state\gateway.port -Raw).Trim()
```

### Step 13 — verify clean shutdown

```powershell
powershell -ExecutionPolicy Bypass -File .\windows\STOP-GATEWAY.ps1
Test-Path .\state\gateway.pid
(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) -eq $null
```

Pass: `False` (no PID file) and `True` (nothing listening). Optional: run
`.\windows\TEST-GATEWAY.ps1` while running to exercise all six built-in checks at once.

---

## 5. Claude Desktop configuration (Developer → Configure Third-Party Inference)

Set the fields **exactly** as below.

| Field | Value |
|---|---|
| Inference provider | `Gateway` |
| Authentication method | `Static API key` |
| Gateway base URL | `http://127.0.0.1:<port>` (the port printed by START; e.g. `http://127.0.0.1:8787`) |
| API key | the contents of `state\gateway-token.txt` |
| Authentication scheme | `Bearer` |

Notes that matter:

* The URL is **plain HTTP on loopback**. If your Claude Desktop build rejects a non-HTTPS
  base URL, that is a client restriction, not a gateway bug — record it as BLOCKED and use
  the Claude Code CLI path instead (it accepts `http://127.0.0.1`).
* Supported mock model identifiers the gateway advertises: **`lab-mock-claude`** and
  **`mock-claude-model`** (from `GET /v1/models`). If the UI needs a model name, use
  `lab-mock-claude`. Do **not** invent `claude-*` model ids — the gateway will still answer,
  but nothing downstream is real and you should not record it as model discovery.
* If the UI only offers `ANTHROPIC_BASE_URL`/env-style config instead of these fields,
  follow the UI; the values are the same three (URL, key, Bearer).

### Before you change anything

```powershell
$appdata = $env:APPDATA
Copy-Item "$appdata\Claude\claude_desktop_config.json" `
          "$appdata\Claude\claude_desktop_config.json.phase4b-backup" -ErrorAction SilentlyContinue
```

If the file does not exist, there is nothing to overwrite; the UI writes its own.
Exit Claude Desktop fully (tray → Quit) before editing, reopen after.

### Rollback

```powershell
$appdata = $env:APPDATA
Copy-Item "$appdata\Claude\claude_desktop_config.json.phase4b-backup" `
          "$appdata\Claude\claude_desktop_config.json" -Force
```

Then in the UI set provider back to the default. Alternatively remove the Gateway entry.
Nothing else on your machine was modified.

### Troubleshooting the four failure classes

| Symptom | Likely cause | Check / fix |
|---|---|---|
| **Connection failure** / "cannot reach" | wrong port, gateway not running, or client refuses HTTP loopback | re-run step 8 with `curl.exe`; confirm `state\gateway.port`; if curl works but the UI fails, the UI rejects `http://` — mark BLOCKED |
| **Model discovery empty** or model rejected | UI expects its own model catalogue, not `GET /v1/models` | `curl.exe -s -H "Authorization: Bearer $token" http://127.0.0.1:$port/v1/models` should list `lab-mock-claude`, `mock-claude-model`; enter `lab-mock-claude` manually |
| **Authentication failure (401)** | token mismatch (rotated with `-NewToken`, or stale copy) | `(Get-Content .\state\gateway-token.txt -Raw).Trim()` and paste exactly; no trailing newline |
| **Unsupported protocol feature** | client requests reasoning, prompt caching, server tools, `previous_response_id` | the gateway answers `/health` with `supports_reasoning:false`, `supports_prompt_caching:false`; these are explicitly unsupported and must be recorded as such, not worked around |

---

## 6. Native Claude Desktop test sequence (CC-D01 … CC-D16)

Run **one prompt at a time**, capture evidence, then move on. Use a disposable workspace
folder you can delete, e.g. `C:\Phase4B\work`. Create it once:

```powershell
New-Item -ItemType Directory -Force -Path C:\Phase4B\work | Out-Null
Set-Content -Path C:\Phase4B\work\lab-fixture.txt -Value "fixture contents: the answer is 42"
```

After **every** test, collect evidence (§7). Pass criteria are behavioural; the gateway
log line is the arbiter for "did the request reach the mock".

> The mock selects scenarios only by keywords in your latest message and by the tools the
> client actually sends. If a client sends no file tools, the mock says so (CC-11) instead
> of inventing one. That is correct behaviour, not a failure.

### CC-D01 — basic gateway connectivity
* **Prepare:** gateway running; UI configured per §5.
* **Prompt:** `hello`
* **Expected gateway request:** `POST /v1/messages` (streaming), 200.
* **Expected client behaviour:** one short assistant message beginning with the banner.
* **Log evidence:** `"POST /v1/messages HTTP/1.1" 200`.
* **Pass:** banner text visible in the reply.
* **Fail:** no reply, connection error, or the reply does not contain `not Claude, not Arena`.
* **Troubleshoot:** §5 connection row; confirm port.

### CC-D02 — model discovery
* **Prepare:** same.
* **Action (not a prompt):** in the UI, view available models or reload the provider.
* **Prompt (sanity):** `hello`
* **Expected gateway request:** `GET /v1/models` if the client queries it; otherwise only the Messages POST.
* **Expected client behaviour:** model `lab-mock-claude` selectable or accepted.
* **Log evidence:** optional `"GET /v1/models"` 200; mandatory successful Messages POST.
* **Pass:** `lab-mock-claude` is accepted and `hello` yields the banner.
* **Fail:** UI insists on a model id it will not accept, or discovery empty *and* cannot enter one manually.
* **Troubleshoot:** §5 model discovery row; test `GET /v1/models` with curl.

### CC-D03 — plain-text response
* **Prompt:** `hello`
* **Expected request:** `POST /v1/messages`, `stop_reason:"end_turn"`.
* **Expected behaviour:** single text block, no tool calls.
* **Log evidence:** one POST 200.
* **Pass:** text contains `CC-01`.
* **Fail:** truncation, empty body, or an unexpected `tool_use`.
* **Troubleshoot:** repeat step 9 with curl to isolate client vs gateway.

### CC-D04 — incremental streaming
* **Prompt:** `stream this answer`
* **Expected request:** `POST /v1/messages` with `stream:true` (the client decides).
* **Expected behaviour:** text appears progressively, not all at once.
* **Log evidence:** one POST 200; server-side the response finishes with `message_stop`.
* **Pass:** visible incremental rendering and no stall.
* **Fail:** client shows a spinner then nothing, or output arrives only at the end and then hangs.
* **Troubleshoot:** `curl.exe -N` step 10 proves the gateway streams; if curl streams but UI does not, the client buffers — record NOT_TESTED, do not edit code.

### CC-D05 — native file read
* **Prepare:** workspace contains `lab-fixture.txt` (above). Grant file tools if the UI asks.
* **Prompt:** `please read the file lab-fixture.txt`
* **Expected request:** `POST /v1/messages` with a tool registry containing a read-type tool; the mock returns `tool_use` with **your client's** tool name and schema.
* **Expected client behaviour:** client executes its own Read tool, shows the file content, then sends a second request containing the result.
* **Log evidence:** two POSTs: the first issues the call, the second carries the tool result.
* **Pass:** the mock's continuation quotes the file content the **client** returned.
* **Fail:** the gateway is asked to read the file, or the client claims the gateway read it.
* **Troubleshoot:** if step 1 shows a plain CC-11 text, the client did not send a read tool — check tool permissions in the UI.

### CC-D06 — read-result continuation with a random nonce
* **Prepare:** create a nonce file once:
  ```powershell
  $nonce = -join ((48..57)+(97..102) | Get-Random -Count 16 | ForEach-Object {[char]$_})
  Set-Content C:\Phase4B\work\nonce.txt -Value $nonce
  "nonce: $nonce"
  ```
* **Prompt:** `read the file nonce.txt and tell me the nonce you saw`
* **Expected request:** tool_use whose `input.nonce` is the gateway's own nonce; after the client returns the file contents, a continuation request.
* **Expected client behaviour:** client reads the file, returns content; mock echoes the value it received.
* **Log evidence:** two POSTs; second is the continuation.
* **Pass:** the assistant's continuation contains the **same nonce you wrote to the file** (proving the round-trip went through the client).
* **Fail:** the client never returns a tool result, or the continuation fabricates a different value.
* **Troubleshoot:** compare `nonce.txt` with the transcript; if the client silently denied the read, see CC-D08.

### CC-D07 — native file creation in a disposable workspace (permission handling)
* **Prepare:** in the UI, ensure write/edit tools are available; do **not** pre-approve broadly.
* **Prompt:** `cc-05 please create a new file created-by-desktop.txt with the text hello from phase 4b`
* **Expected request:** tool_use naming the client's write tool with a path the client chooses.
* **Expected client behaviour:** a **permission prompt** appears; approving creates the file; denying creates nothing.
* **Log evidence:** first POST issues the call; a second POST follows only after the client decides.
* **Pass:** the prompt appears; on approve, `created-by-desktop.txt` exists in the workspace; the mock's continuation acknowledges it.
* **Fail:** a file is created without any prompt, or the gateway claims to have written it.
* **Troubleshoot:** if no prompt and file exists, your client had pre-approved edits — that is a client setting, record it.

### CC-D08 — explicit permission denial
* **Prepare:** same as CC-D07; delete `created-by-desktop.txt` if present.
* **Prompt:** `cc-05 please create a new file denied-by-desktop.txt`
* **Expected request:** tool_use for the write tool.
* **Expected client behaviour:** permission prompt → **Deny**.
* **Log evidence:** only the first POST; no result for the denied call.
* **Pass:** file absent; assistant acknowledges the denial or stops; nothing retried.
* **Fail:** file created after denial, or infinite retries.
* **Troubleshoot:** the mock never retries a denied call (CC-06 path); if you see retries, check client retry settings, not the gateway.

### CC-D09 — multiple native tool requests
* **Prepare:** two harmless tools available (e.g. read + list).
* **Prompt:** `use two tools to inspect this workspace`
* **Expected request:** a turn that yields two independent `tool_use` blocks.
* **Expected client behaviour:** executes both, returns both results.
* **Log evidence:** POST issuing two calls; continuation POST with two results.
* **Pass:** both calls executed; continuation references both.
* **Fail:** only one call issued, or client refuses multi-tool.
* **Troubleshoot:** if the client sends fewer than two tools, mock answers CC-11 — that is correct.

### CC-D10 — sequential native tool requests
* **Prompt:** `sequential chain: read lab-fixture.txt then echo the value`
* **Expected request:** first call (read); continuation must be answered by the client before the mock can issue the dependent second call.
* **Expected client behaviour:** read, return; second call; return.
* **Log evidence:** three POSTs (issue, continuation issuing second call, final continuation).
* **Pass:** the second call's argument derives from the first result.
* **Fail:** the mock skips the dependency, or client sends both results at once.
* **Troubleshoot:** check the transcript order; the gateway never reorders tool results.

### CC-D11 — native MCP tool discovery
* **Prepare:** register the fixture MCP server (§8) with Claude Desktop; restart the app.
* **Prompt:** `check the mcp fixture`
* **Expected request:** a Messages POST whose tool registry now includes your MCP tool (name depends on the client's naming — do not assume a prefix).
* **Expected client behaviour:** lists/calls the fixture tool, or reports it is unavailable.
* **Log evidence:** POST with a larger tool count; possibly an MCP `tools/list` in the client log.
* **Pass:** `fixture_value` (or whatever the client named it) appears as an available tool.
* **Fail:** tool missing despite registration.
* **Troubleshoot:** §8 "did it run on my machine" checks; verify the server starts standalone first.

### CC-D12 — native MCP execution
* **Prompt:** `call the phase4a-fixture fixture_value tool with key answer`
* **Expected request:** tool_use for the MCP-exposed tool; the mock will only use a tool the client actually supplied.
* **Expected client behaviour:** client performs the MCP call (**outside** the gateway), returns result `{"key":"answer","value":42}`.
* **Log evidence:** POST issuing the call; continuation POST with the result; gateway log never shows MCP traffic.
* **Pass:** `42` appears, sourced from the MCP server process on **your** machine.
* **Fail:** 42 appears without an MCP process running (that would mean fabrication — investigate).
* **Troubleshoot:** run the fixture server manually (§8) and confirm it returns 42 before blaming the client.

### CC-D13 — cancellation
* **Prompt:** `cc-12 start a long stream`
* **Expected request:** a long streaming POST.
* **Expected client behaviour:** you press **Stop**; the stream halts.
* **Log evidence:** gateway log shows `cancel_turn turn=… reason=client disconnect` (or `client write failed`).
* **Pass:** stream stops promptly; a later prompt still works.
* **Fail:** the gateway keeps running after Stop (check the log for cancel lines), or the next prompt fails.
* **Troubleshoot:** if no cancel line, the client may keep the socket open — wait ~1 s and re-check.

### CC-D14 — historical conversation replay
* **Prepare:** complete CC-D05, CC-D06 or CC-D12 first so the conversation contains an accepted tool result.
* **Prompt:** `continue from the previous result and summarize it`
* **Expected request:** a POST carrying the full history, including the earlier tool_result.
* **Expected client behaviour:** sends history; gateway accepts it (replay is acknowledged, not re-applied).
* **Log evidence:** POST 200; no `409` in the log.
* **Pass:** the conversation continues; no duplicate-result error.
* **Fail:** `409` appears in the log → capture it, that is a regression.
* **Troubleshoot:** `Select-String -Path .\state\gateway.log -Pattern " 409 "`.

### CC-D15 — new conversation isolation
* **Prepare:** start a **new** chat in the client.
* **Prompt:** `hello in a new conversation`
* **Expected request:** a fresh POST with only the new history.
* **Expected client behaviour:** no reference to the old conversation.
* **Log evidence:** a new POST; `/health` counters show more turns.
* **Pass:** the new chat knows nothing about the old one; no cross-talk.
* **Fail:** the new chat references prior content (client bug) or a `409 unknown_call_id`.
* **Troubleshoot:** if the client resends a replay, that is CC-D14's path; if it invents prior context, that is the client, not the gateway.

### CC-D16 — gateway restart behaviour
* **Prepare:** gateway running, token saved in the UI; a conversation in progress.
* **Action:** STOP then START (§4 steps 11–12). The token is **reused** by design.
* **Prompt after restart:** `hello after restart`
* **Expected request:** normal POST after restart; no auth failure.
* **Expected client behaviour:** reconnects transparently (or after one retry).
* **Log evidence:** gateway log starts fresh; the POST appears in the new log.
* **Pass:** the stored API key still works; the reply carries the banner.
* **Fail:** `401` after restart → token was rotated (`-NewToken`) or the file was replaced; re-paste it.
* **Troubleshoot:** confirm `Reusing existing token` was printed at START; re-read `state\gateway-token.txt`.

---

## 7. Evidence collection (do this per test)

Keep one folder per test; the gateway log is the spine of every claim.

```powershell
cd C:\Phase4B
$tag = "CC-D05"   # change per test
New-Item -ItemType Directory -Force -Path ".\evidence\$tag" | Out-Null

# 1) gateway log slice for this window
Copy-Item .\state\gateway.log ".\evidence\$tag\gateway.log"

# 2) gateway health snapshot
curl.exe -s "http://127.0.0.1:$port/health" | Out-File ".\evidence\$tag\health.json" -Encoding utf8

# 3) what the gateway saw (counts)
Select-String -Path .\state\gateway.log -Pattern "POST /v1/messages" |
  Measure-Object | Select-Object -ExpandProperty Count

# 4) the transcript: copy the client's message text into transcript.txt yourself
#    (do not fabricate; paste what you actually saw)
notepad ".\evidence\$tag\transcript.txt"
```

Record for each test: **what you sent**, **what the client did** (screenshots are fine),
**the gateway log lines**, and one verdict from: PASS / FAIL / BLOCKED / NOT_TESTED.
Never upgrade a verdict because "it looked like it worked" — the log line or the file on
disk is the evidence.

At the end, one summary table goes in `handover/PHASE4B-RESULTS.md` (template included).

---

## 8. MCP setup (local fixture only — never public)

The shipped fixture server: `src\gateway\mcp\server.py`, one read-only tool
`fixture_value` (`answer` → 42, `zero` → 0). It uses stdio; it never opens a port.

**Confirm it runs on your machine, first, standalone:**

```powershell
cd C:\Phase4B
'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"ps","version":"0"}}}' |
  python .\src\gateway\mcp\server.py
```

You should see one JSON line with `"serverInfo":{"name":"phase3-fixture-mcp"...}`.

**Register with Claude Code** (project scope). Create `.mcp.json` in `C:\Phase4B`:

```json
{
  "mcpServers": {
    "phase4a-fixture": {
      "command": "python",
      "args": ["C:\\Phase4B\\src\\gateway\\mcp\\server.py"]
    }
  }
}
```

Use the **absolute** path; escape backslashes in JSON. If your path has spaces, keep it as
one JSON string (`"C:\\My Folder\\Phase4B\\src\\..."`) — the client passes it as a single
argument.

**Register with Claude Desktop** — same block inside `claude_desktop_config.json`
(`%APPDATA%\Claude\`), merged into whatever `mcpServers` you already have (do not replace
other entries). Back it up first (§5).

**Do not assume a tool-name prefix.** Claude Code and Desktop may expose the tool as
`fixture_value`, `phase4a-fixture__fixture_value`, `mcp__phase4a-fixture__fixture_value`,
or another scheme. CC-D11 explicitly asks the client to **list** tools; record the actual
name you see rather than predicting it.

**How to prove the MCP call ran on your Windows machine, not in the sandbox or gateway:**

1. The gateway log must show **no** MCP traffic — grep it:
   `Select-String -Path .\state\gateway.log -Pattern "fixture_value"` → **no output** is the
   expected result (the gateway never sees MCP traffic; it only sees the tool result the
   client returns).
2. A real OS process must exist during the call:
   `Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Select-Object ProcessId,CommandLine`
   → one entry whose `CommandLine` contains `mcp\server.py`.
3. The MCP server is stdio-only: it has **no listening port**, so it cannot be reached from
   outside. Confirm: `Get-NetTCPConnection | Where-Object OwningProcess -eq <that PID>` →
   nothing.
4. Kill the MCP process and repeat CC-D12 → the call must fail. That change of behaviour is
   the proof the work happened locally, not in the mock.

---

## 9. API Anything — optional, separate, do not couple

Only if you want to exercise it. Requirements: **Node.js ≥ 22.13.0**
(`node --version`). It is **not** part of the gateway and must stay out of its runtime.

```powershell
node --version    # must be >= v22.13.0, else stop here (record BLOCKED, no bypass)
New-Item -ItemType Directory -Force -Path C:\Phase4B\aa-disposable | Out-Null
cd C:\Phase4B\aa-disposable
git clone https://github.com/goodnight000/api-anything .
git checkout 0a2f1c36
```

Read the repo's install notes **before** running any script it ships. If it wants to point
at an external service, point it at a **local, harmless fixture** you own instead — a tiny
HTTP server in the same disposable folder returning fixed JSON. Do **not** configure it
against Arena's website or any provider, and do not add it as a gateway dependency.
Record its own results separately; they never contribute to the gateway's pass counts.

---

## 10. Absolute restrictions (repeat, because they are easy to violate by accident)

* No `https://api.arena.ai`, no other external inference provider, no Arena website automation.
* No private/undocumented endpoints; no Arena cookies, session credentials, or account data.
* No tunnels, reverse proxies, or public MCP endpoints. Loopback only.
* No claim of real Arena or Claude inference. The gateway is mock-backed throughout.
* No system-wide execution-policy change, no firewall edits, no TLS weakening.

---

## 11. Phase 4B acceptance checklist

Mark each item only with the evidence named beside it.

- [ ] Archive hash matches §1 — evidence: `Get-FileHash` output.
- [ ] Python ≥ 3.11 — evidence: `python --version` output.
- [ ] Group A tests pass — evidence: `run-tests.py --groups A --repeat 1` output.
- [ ] Gateway starts; port and token recorded — evidence: START output + `state\gateway.port`.
- [ ] Health OK — evidence: `/health` JSON (`is_mock:true`, `is_real_model:false`).
- [ ] Authenticated Messages request — evidence: response body with the banner + CC-01.
- [ ] SSE streams incrementally — evidence: curl `-N` output or client rendering.
- [ ] Claude Desktop configured — evidence: screenshot of the five fields (key redacted).
- [ ] CC-D01…CC-D16 each carry a verdict + log slice — evidence: `evidence\CC-Dxx\*`.
- [ ] Permission prompt observed at least once (CC-D07) — evidence: transcript/screenshot.
- [ ] Denial creates nothing (CC-D08) — evidence: `Test-Path` result.
- [ ] Cancellation reaches the gateway (CC-D13) — evidence: `cancel_turn` in the log.
- [ ] Restart keeps auth working (CC-D16) — evidence: post-restart POST 200.
- [ ] MCP discovery + execution (CC-D11/12) — evidence: client tool list + `42` + MCP process check.
- [ ] Clean shutdown (step 13) — evidence: `Test-Path` False, no listener.
- [ ] No external calls made by the gateway — evidence: your own observation + §2 limits noted honestly.
- [ ] Results table filled in `handover/PHASE4B-RESULTS.md`, verdicts not inflated.

If any item cannot be executed (e.g. the Desktop build rejects HTTP loopback), record
**BLOCKED** with the exact error text. That is a valid, valuable result — not a failure of
the procedure.

---

## 12. Deliverables that accompany this handover

| Item | Where |
|---|---|
| Archive | `arena-phase4a-gateway-lab.zip` (+ `SHA256SUMS-phase4a.txt`) |
| Per-issue acceptance | `reports/phase4a/acceptance-report.md` |
| CLI results | `reports/phase4a/cc-cli-results.json` (+ `cc-cli-artifacts/`) |
| Reproduction record | `reports/phase4a/review-reproduction.json` |
| Clean archive | `reports/phase4a/clean-archive.md` |
| Remaining blockers | `reports/phase4a/remaining-blockers.md` |
| Grouped tests | `reports/phase4a/test-groups.json`, `test-groups.md` |
| Security assessment | `docs/phase4a-security-assessment.md` |
| Windows instructions | §4 above + `windows/README-FIRST.md` + `windows/guides/*` |
