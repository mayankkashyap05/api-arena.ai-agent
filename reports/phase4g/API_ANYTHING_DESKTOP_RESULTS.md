# API Anything Native Desktop Results

Status: **NOT_TESTED**. No API Anything Desktop tool has been invoked during
Phase 4G.

## Source-supported route

The pinned integration harness launches the real API Anything CLI and MCP
stdio server against the owned loopback fixture, with Node `>=22.13.0`, a
disposable `API_ANYTHING_HOME`, `API_ANYTHING_LOCAL_ONLY=1`, and the site scope
`--sites local-fixture --no-learn`. Its reported scoped per-operation tool is
`local-fixture__value`; the exact Desktop-prefixed name and complete input
schema still must be read from the client before prompting.

The Lab mock classifies a tool containing `fixture` as a fixture tool, and
CC-10 selects an exact client-declared fixture tool and fills the `key` field
only if the client's schema declares it. This provides a source-supported
native continuation path without adding a speculative gateway operation.

## Acceptance boundary

Use only a fresh project-scoped API Anything process with a temporary home
containing the dedicated fixture catalog, `--sites local-fixture --no-learn`,
and the owned HTTP fixture. Do not invoke the existing broad API Anything
connector shown in the old Desktop session. Do not use learning, login, writes,
or any external service.

Required evidence is the actual client schema and selected tool name, the
gateway request/call ID, the local API Anything process, a fixture request
record with a fresh process nonce, the correlated MCP result, and CC-10's
continuation. No such evidence exists yet.
