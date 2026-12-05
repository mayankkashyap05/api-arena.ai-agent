# Native MCP Execution Results

Status: **NOT_TESTED after merge; historical Desktop block still stands**.

## Current evidence

- Merged source uses stable MCP server identity `phase4c-fixture-mcp` and
  writes optional sanitized invocation records when
  `ARENA_FIXTURE_AUDIT_FILE` is set.
- The project fixture accepts `fixture_value` with the harmless key `answer`
  and returns `42`. Its audit record contains the server/tool identity, allowed
  key, invocation ID when supplied, outcome and result digest; it excludes raw
  argument values and result content.
- The fresh Phase 4G `.mcp.json` points only to the project-owned
  `src/gateway/mcp/server.py` and a new local audit path under
  `reports/phase4g/workspaces/mcp-fixture/`.
- Claude Desktop's visible prior CC-09 session showed the fixture tool in the
  declared tool inventory, then a **Blocked** card. The final response was
  CC-01. The UI dated it about nine hours before this inspection. This is a
  historical screen state, not new Phase 4G execution.
- The new Phase 4G audit file is absent before a fresh invocation. No claim is
  made that a new request reached the fixture.

## Acceptance procedure

Use a fresh local Code session with only the disposable
`reports/phase4g/workspaces/mcp-fixture` workspace trusted. Approve only the
project-owned fixture if the client presents its normal approval UI. Use the
current source prompt:

```text
CC-09: Call the project MCP fixture_value tool with key answer and report the result.
```

Record the exact client-declared tool name/schema, approval choice, call ID,
fixture process/audit evidence, result and CC-10 continuation. If the client
blocks again, preserve the exact explanation and determine whether the audit
file changed; do not bypass the block.

The broader API Anything connector visible in the existing Desktop session is
not the target for this test. The API Anything acceptance must use a separate
project-scoped server configured with `--sites local-fixture --no-learn`, a
disposable `API_ANYTHING_HOME`, and the locally owned HTTP fixture.
