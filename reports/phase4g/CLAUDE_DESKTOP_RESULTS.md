# Claude Desktop Results

Status: **POST-MERGE ACCEPTANCE NOT_TESTED**.

Claude Desktop is installed and running. Its loaded package version appears as `18.35363.2.0` in the app resource URI. The visible model control in the current old session showed
`mock-claude-model`; its environment showed the historical
`reports/phase4c/mcp-fixture-workspace` workspace. The visible CC-09 conversation
was about nine hours old: the fixture operation card was `Blocked`, followed by
a CC-01 plain-text response. This confirms only the old displayed outcome.

The current local machine has no gateway listener on `127.0.0.1:8787`. The
historical `%LOCALAPPDATA%\ArenaGateway-Phase4C` state directory is missing.
The existing Desktop credential was not inspected. No provider profile or
credential was changed, and the gateway was not started or restarted.

The project source supports the following exact native prompts, recorded in
`NATIVE_TOOL_RESULTS.md`. Actual acceptance needs a fresh session, the
appropriate disposable workspace, normal permissions, and lifecycle evidence.
The current working profile remains unmodified until its gateway token state
can be recovered or the user authorizes a replacement.
