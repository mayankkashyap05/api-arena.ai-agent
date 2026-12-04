# Claude Desktop (Windows) test plan

> **Status: NOT_TESTED — not executable in this environment.** The Arena Linux
> sandbox cannot run Claude Desktop for Windows. Nothing here was executed.

## Intended configuration

Per the Phase 3 brief (and to be verified against the *installed* version's
UI—developer settings change between releases):

- UI path: **Developer → Configure Third-Party Inference**
- Provider: **Gateway**
- Authentication: **Bearer**
- API key: locally generated gateway token (`gtw_…`)
- Base URL: `http://127.0.0.1:8787`

> ⚠️ The brief's assertion that Desktop is configured via this UI is
> **user-reported**, not verified here. Desktop settings are separate from the
> CLI's environment variables; do not assume `ANTHROPIC_BASE_URL` affects
> Desktop.

## Procedure (manual, on the user's Windows machine)

1. Start the gateway: `.\scripts\start.ps1 -Port 8787 -Token "gtw_<yours>"`.
2. Verify: `.\scripts\healthcheck.ps1 -Port 8787 -Token "gtw_<yours>"` → `ok=True`.
3. Open Claude Desktop → Developer → Configure Third-Party Inference.
4. Enter: Provider=Gateway, Auth=Bearer, Key=`gtw_<yours>`, Base URL=`http://127.0.0.1:8787`.
5. Save, restart the app if prompted.
6. Start a new conversation with the Code tab and send: `hello`.
7. **Expect** the mock sentence: "This is a deterministic mock response…". If you
   see any real model output, stop: the client is not pointed at the gateway.
8. Check the gateway log for `POST /v1/messages HTTP/1.1 200`.

## Rollback

- Revert the Developer → Third-Party Inference fields to their previous values
  (record them **before** changing anything).
- Or remove the app's settings entry per the installed version's docs.
- The gateway holds no user data; stopping it destroys all session state.
- **Do not** disable certificate verification globally on the machine.

## TLS (only if the installed app demands HTTPS)

Some builds accept only `https://` base URLs. Preferred safe options, in order:

1. Check whether the build accepts `http://127.0.0.1` (loopback is exempt from
   most mixed-content policies). Use it if accepted.
2. If not: run a **local reverse proxy** (e.g. Caddy) terminating TLS for
   `localhost` with a certificate trusted **only** in the Windows user trust
   store (`certutil -addstore -user Root`), proxying to `http://127.0.0.1:8787`.
   Trust scope: current user. Never disable chain validation.
3. Do not bind the gateway to anything but loopback.

## What a success means

A rendered mock response through Desktop proves **client↔gateway transport** on
that machine for that app version. It does **not** prove Arena compatibility and
does not authorize any upstream use.
