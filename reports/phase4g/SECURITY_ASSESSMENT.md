# Phase 4G Security Assessment

Status: **SOURCE REVIEW COMPLETE; runtime verification pending**.

## Verified in source

- The gateway binds to `127.0.0.1`; the launcher accepts a state directory and
  keeps tracing disabled unless `-TraceLifecycle` is passed.
- `src/gateway/tracing.py` uses an allowlist of metadata fields. It can write
  request/session identifiers, model/scenario, tool name and call ID,
  validation/result status, replay/cancellation/terminal state and a result
  digest. It receives no prompts, system messages, credentials, tool arguments
  or result bodies.
- The project MCP audit is opt-in. It records only constrained tool/key
  metadata, call identity, outcome and a result digest. Audit failure does not
  change tool execution.
- The API Anything fixture's optional request log records method/path, query
  key names and body length/digest, not raw request bodies or headers.
- No saved Claude credential was opened or printed. No live trace or gateway
  log exists in the historical state path because that directory is absent.

## Runtime checks still needed

Review a trace produced by a real acceptance request, confirm its location and
ACL, verify no sensitive values occur, then disable tracing and remove or
retain the trace according to the user's choice. Repeat for the new MCP audit
and API Anything fixture log after actual requests.

## Test harness finding

`tests/phase4a/windows_lifecycle.py` and the historical Phase 4B CLI helper
include `-ExecutionPolicy Bypass`. The supplied Group F invocation overrides
this argument with `powershell.exe -NoProfile`; no bypass flag or system policy
change is used. The historical CLI helper is not being invoked for Phase 4G.

No Arena endpoint, website session, cookie or authentication traffic was used.
The actual Arena reasoning transport remains blocked.
