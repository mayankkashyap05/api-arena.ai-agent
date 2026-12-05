# Claude Code CLI using the Windows mock gateway

Run the Windows smoke test before pointing a client at the gateway. Use a disposable profile and an empty workspace for this experiment. In a dedicated PowerShell session, export the printed loopback base URL and use the client token file to set the Bearer credential. Keep the administrative token out of client settings.

Claude Code validates model names against its built-in list. The fixture IDs
(`lab-mock-claude`, `mock-claude-model`) are not built-in, so every selection
path must be pointed at the fixture ID, or the CLI prints an
`unrecognized_model` diagnostic. The gateway accepts any model string; the
diagnostic is CLI-side only and does not block traffic once the paths below
are set. Set them before starting the CLI (they are read at startup):

```powershell
$port = (Get-Content .\state\gateway.port -Raw).Trim()
$env:ANTHROPIC_BASE_URL = "http://127.0.0.1:$port"
$env:ANTHROPIC_AUTH_TOKEN = (Get-Content .\state\gateway-token.txt -Raw).Trim()
$env:ANTHROPIC_MODEL = 'lab-mock-claude'
$env:ANTHROPIC_DEFAULT_SONNET_MODEL = 'lab-mock-claude'
$env:ANTHROPIC_DEFAULT_OPUS_MODEL = 'lab-mock-claude'
$env:ANTHROPIC_DEFAULT_HAIKU_MODEL = 'lab-mock-claude'
$env:ANTHROPIC_CUSTOM_MODEL_OPTION = 'lab-mock-claude'
$env:ANTHROPIC_CUSTOM_MODEL_OPTION_NAME = 'Arena lab deterministic mock'
$env:CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY = '1'
claude --bare --strict-mcp-config --model lab-mock-claude -p hello
```

A successful turn returns the lab banner and CC-01. For native tool checks, start a normal interactive session in the disposable workspace so the client can surface actual permissions. Use `lab-fixture.txt` for Read and `lab-disposable-write.txt` for Write. Register only the local fixture for MCP. Close the test shell and stop the gateway after the run.

See the [Windows CLI evidence](../../reports/phase4b/CLAUDE_CODE_CLI_RESULTS.md) and [official model configuration guide](https://code.claude.com/docs/en/model-config).
