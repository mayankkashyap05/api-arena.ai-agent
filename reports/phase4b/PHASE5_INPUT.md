# Phase 5 input

Finish Phase 4B with an authenticated listener reachable from the Windows test clients and a filesystem where protected token DACLs can be verified. Run the packaged start, test and stop scripts. Check persisted fallback port, token reuse and rotation, isolation of administrative credentials, log creation, cancellation and an authenticated fresh turn after restart.

Once the HTTP baseline passes, connect the disposable Claude Code client using the exact mock ID. Prove Read with a randomly generated `lab-fixture.txt` nonce that the mock never receives before Read. Test a separately approved Write to `lab-disposable-write.txt` and record a later explicit denial. Approve only the disposable MCP fixture, confirm discovery, invoke it through Claude Code, stop that fixture process and observe the failure. Repeat with the Desktop Code tab using the documented gateway form.

Keep the provider interface boundary. A future Arena handoff requires authorization to call an Agent Mode interface, submit external tool schemas and correlated results, exclude hosted execution, stream, cancel and isolate sessions. Preserve `ARENA_UPSTREAM_BLOCKED` until public documentation or provider authorization establishes that contract.

## Official documentation reviewed on 2026-12-05

- CLI base URL, auth and Desktop settings. [Claude Code gateway setup](https://code.claude.com/docs/en/llm-gateway-connect)
- Session header, Messages protocol and streaming. [Claude Code gateway compatibility](https://code.claude.com/docs/en/llm-gateway-protocol)
- Custom model option and supported-model caveats. [Model configuration](https://code.claude.com/docs/en/model-config) · [Gateway support policy](https://code.claude.com/docs/en/llm-gateway)
- Native tool path and MCP. [How Claude Code works](https://code.claude.com/docs/en/how-claude-code-works) · [Claude Code MCP](https://code.claude.com/docs/en/mcp)
- Protocol references. [Claude Platform](https://platform.claude.com/docs) · [OpenAI API](https://developers.openai.com/api/docs) · [MCP specification](https://modelcontextprotocol.io)
- Desktop configuration and model discovery. [Claude Desktop on third-party inference](https://claude.com/docs/third-party/claude-desktop/gateway)
