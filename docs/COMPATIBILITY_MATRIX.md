# Phase 4B compatibility matrix

`H` means historical Phase 4A evidence. `W` means observed in this Windows run. `B` means blocked. `P` means partial. A dash means no verification applies or none is available. Unit checks on Windows do not imply live Windows HTTP. Linux and SDK history is based on the shipped reports.

| Feature | Implemented | Unit-tested | Linux-tested | Windows-tested | HTTP-tested | SDK-tested | Claude Code CLI-tested | Claude Desktop-tested | Actual Arena-tested |
|---|---|---|---|---|---|---|---|---|---|
| Gateway startup | Yes | W | H | W foreground, B packaged | B | — | — | — | — |
| Authentication | Yes | W source and logic | H | B HTTP | H | H | H Linux | — | — |
| Model discovery | Yes | — | H | B HTTP | H | — | P Windows model diagnosis | — | — |
| Anthropic Messages | Yes | W fixture and encoding | H | B HTTP | H | H | H Linux, B Windows | — | — |
| OpenAI Chat Completions | Yes | W encoding | H | B HTTP | H | H, B Windows | — | — | — |
| OpenAI Responses | Yes | W encoding | H | B HTTP | H | H, B Windows | — | — | — |
| Incremental streaming | Yes | W fixture and encoding | H | B wire | H | H | H Linux | — | — |
| Native Read | Client | W mock requests | H | B native | H request grammar | H request grammar | H Linux | — | — |
| Native Write | Client | W mock requests | H mock | B native | H request grammar | — | H Linux denial only | — | — |
| Tool-result continuation | Yes | W | H | W state, B wire | H | H | H Linux | — | — |
| Permission denial | Client and result state | W error fixture | H | B native | H mock | — | H Linux plan boundary | — | — |
| Multiple tool calls | Yes | W fixture | H | B native | H mock | — | — | — | — |
| Sequential tool calls | Yes | W fixture | H mock | B native | H older mock | — | — | — | — |
| Session isolation | Partial | W | H older scope | W state, B wire | H older scope | — | — | — | — |
| Replay handling | Yes | W | H | W state, B wire | H | H | H Linux | — | — |
| Cancellation | Yes | W state | H | B streaming runtime | H | — | H Linux | — | — |
| MCP discovery | Yes, stdio | W | H | W stdio | — | H, B Windows | P Windows config pending approval | — | — |
| MCP execution | Yes, stdio | W | H | W stdio | — | H, B Windows | — | — | — |
| Token persistence | Yes | B DACL round trip | H token helpers | B persistent path | — | — | — | — | — |
| Gateway restart | Partial | W pending state loss | — | W process boot, B token reuse | — | — | — | — | — |
| Secure shutdown | Yes | W | H process cleanup | W | — | — | P gateway stopped | — | — |
| External network restrictions | Loopback bind and mock-only runtime | W source | H in-process probes | W bind, P egress evidence | — | — | P Windows process probe | — | — |
| Official Arena inference API exclusion | Yes | W source | H | W startup source and log | — | — | — | — | — |
| Actual Arena Agent Mode inference | BLOCKED | — | — | — | — | — | — | — | BLOCKED |
