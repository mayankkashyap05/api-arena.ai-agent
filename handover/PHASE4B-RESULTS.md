# Phase 4B results — to be completed on YOUR Windows machine

Do not pre-fill verdicts. Paste only what you observed. Allowed verdicts:
**PASS / FAIL / BLOCKED / NOT_TESTED** (with the reason for the last two).

Environment (fill once):

| Item | Value |
|---|---|
| Windows edition / build | |
| PowerShell version (`$PSVersionTable.PSVersion`) | |
| Python (`python --version`) | |
| Claude Desktop version | |
| Gateway port used | |
| Archive SHA-256 observed (`Get-FileHash`) | |

| Test | Verdict | Evidence file(s) | Notes (what you actually saw) |
|---|---|---|---|
| Archive hash | | `evidence\hash.txt` | |
| Python ≥ 3.11 | | `evidence\python.txt` | |
| Group A tests | | `evidence\groupA.txt` | |
| Start / health / messages / SSE | | `evidence\steps-8-10.txt` | |
| CC-D01 connectivity | | `evidence\CC-D01\` | |
| CC-D02 model discovery | | `evidence\CC-D02\` | |
| CC-D03 plain text | | `evidence\CC-D03\` | |
| CC-D04 streaming | | `evidence\CC-D04\` | |
| CC-D05 native read | | `evidence\CC-D05\` | |
| CC-D06 nonce continuation | | `evidence\CC-D06\` | |
| CC-D07 file creation + permission | | `evidence\CC-D07\` | |
| CC-D08 denial | | `evidence\CC-D08\` | |
| CC-D09 multiple tools | | `evidence\CC-D09\` | |
| CC-D10 sequential tools | | `evidence\CC-D10\` | |
| CC-D11 MCP discovery | | `evidence\CC-D11\` | |
| CC-D12 MCP execution | | `evidence\CC-D12\` | |
| CC-D13 cancellation | | `evidence\CC-D13\` | |
| CC-D14 history replay | | `evidence\CC-D14\` | |
| CC-D15 new conversation | | `evidence\CC-D15\` | |
| CC-D16 restart auth | | `evidence\CC-D16\` | |
| Clean shutdown | | `evidence\shutdown.txt` | |

## Free-form observations

(Anything surprising: UI wording that differed from §5, tool names actually exposed,
permission prompts shown, ports that fell back, etc.)
