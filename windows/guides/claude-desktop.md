# Claude Desktop gateway lab

First confirm authenticated HTTP and streaming with the Windows gateway smoke test. Use an isolated local project for file and MCP tests. The upstream is the `claude-code-lab` deterministic mock.

Anthropic documents a local configuration form under **Developer → Configure Third-Party Inference**. If the Developer menu is absent, use **Help → Troubleshooting → Enable Developer Mode**. An administrator-managed configuration can make the form read-only. [Claude Code gateway setup](https://code.claude.com/docs/en/llm-gateway-connect)

| Field | Lab value after HTTP verification |
|---|---|
| Inference provider | Gateway |
| Credential kind or authentication method | Static API key |
| Gateway base URL | The printed `http://127.0.0.1:<port>` base URL |
| API key | The value in the private client token file |
| Auth scheme | Bearer |

The loopback HTTP URL is an experimental value for the installed Desktop build. Record any TLS or origin error before changing configuration. Desktop model discovery filters for recognizable Claude IDs. If the form offers an explicit model list, try the exact fixture ID `lab-mock-claude`. If the app rejects it, record the restriction. [Desktop gateway documentation](https://claude.com/docs/third-party/claude-desktop/gateway)

Use the exact prompts and fixture paths in [Phase 4B Desktop results](../../reports/phase4b/CLAUDE_DESKTOP_RESULTS.md). Local MCP registration is separate from inference routing. Use a disposable MCP configuration that declares only the [fixture server](mcp-fixtures.md).
