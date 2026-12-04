# Prompts that select the deterministic scenarios

The `lab` profile chooses a scenario **only** from keywords in your latest user
message (plus the tool registry your client sent). No special header is needed.

| Prompt phrase | Scenario | What you should see |
|---|---|---|
| `hello` | CC-01 | plain mock text |
| `stream this` | CC-02 | incremental text deltas |
| `read the file` (with a Read tool) | CC-03 | one `tool_use` for **your** tool name |
| after you return the result | CC-04 | the value you returned, quoted back |
| `write a file` / `create a file` | CC-05 | write request to a disposable path |
| `sequential chain` | CC-08 | first read, then a dependent second call |
| `two tools` | CC-07 | two independent calls |
| `mcp fixture` | CC-09 | fixture tool use, or a clear "no fixture tool" message |
| `call the fixture mcp tool` | CC-10 | harmless `fixture.echo` invocation |
| no matching tool supplied | CC-11 | "no compatible … tool was supplied" |
| `cancel` | CC-12 | slow stream you can interrupt |

Every reply starts with `[claude-code-lab deterministic mock (not Claude, not Arena)]`.
