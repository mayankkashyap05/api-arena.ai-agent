# BUG_REPRODUCTION — Phases 4D–7 intake

All four defects from the latest independent source review were **reproduced
against the connected repository at commit `baaa7dce109108683351cf3046a71e3eb93ba077`**
before any modification. Evidence level: VERIFIED_RUNTIME (Python 3.11.2, Linux
x86_64, executed in-process against the unmodified `src/gateway` tree).

Reproduction scripts were executed directly against `LabUpstream` / the test
loader; outputs are quoted verbatim below.

---

## BUG-01 — Native Write can select Edit (CONFIRMED)

**Root cause.** `src/gateway/upstream/lab.py::_classify_tool` mapped any tool
name containing `write`, `create` **or** `edit` (with a file-path property) to
one class `"write"`. `CC-05` then selected `write_names[0]` — the first
matching tool **in client registry order**.

**Reproduction (unmodified code).** Registry supplied as `[Edit, Write]`,
prompt `CC-05: create lab-disposable-write.txt`:

```
selected tool: Edit | args: {'file_path': 'lab-disposable-write.txt',
 'old_string': '', 'new_string': 'created by claude-code-lab mock; nonce=nonce123\n'}
BUG PRESENT
```

With registry `[Write, Edit]` the same prompt selected `Write`. Operation
semantics therefore depended on registry ordering, and a Write test could be
executed by the client as an Edit operation (empty `old_string`), while CC-13's
Edit intent was derived from a name-substring filter over the write class.

**Affected behavior.** CC-05 (native Write) could emit an Edit request; no
explicit unavailability when the intended tool class was missing; unrelated
operation substitution.

---

## BUG-02 — CC-14 continuation falls back to CC-07 (CONFIRMED)

**Root cause.** `_continue` recovered the scenario with
`_pick_scenario(_last_user_text(req.messages))`. In a realistic full-history
Anthropic continuation the **latest user message contains only `tool_result`
blocks**, so `_last_user_text` returned `""`, `_pick_scenario("")` returned
`CC-01`, the CC-14 branch was never taken, and the batch fell into the generic
`len(results) > 1` branch labelled **CC-07**. Scenario identity was also
derived from arbitrary text rather than from the actual tool calls being
answered.

**Reproduction (unmodified code).** CC-14 issued two independent Reads
(`lab-multi-read-a.txt`, `lab-multi-read-b.txt`); client returned both results
in one user message with full history:

```
turn-1 calls: [('Read', {'file_path': 'lab-multi-read-a.txt'}),
               ('Read', {'file_path': 'lab-multi-read-b.txt'})]
continuation text: [claude-code-lab deterministic mock (not Claude, not Arena)]
 CC-07: the client returned [{"tool": "Read", "result": {"content": "VALUE_A=alpha-7f3"}, ...
BUG PRESENT (mislabeled CC-07)
```

Additional defects in the same path (identified during reproduction):

* the multi-result aggregation omitted **call ids** (call identities);
* an errored result inside a multi-result batch was aggregated as ordinary
  data with no explicit failure statement and no no-retry guarantee;
* partial completion (1 of 2 results) was silently echoed as a CC-04
  continuation with no mention of the pending sibling call;
* results from older chains could leak into an aggregation because nothing
  keyed the continuation to the actual current transcript chain.

---

## BUG-03 — MCP ambiguity cannot be resolved (CONFIRMED)

**Root cause.** `CC-09` refused to proceed when several fixture-class tools
were present ("Name the fixture tool explicitly"), but **no code path ever
read an explicitly named tool** from the user message. The ambiguity was
therefore unresolvable: every follow-up was refused identically.

**Reproduction (unmodified code).** Registry `[mcp__proj__fixture_value,
mcp__other__fixture_value]`:

```
ambiguous registry -> CC-09: several fixture tools are present
 (mcp__other__fixture_value, mcp__proj__fixture_value); the lab will not guess ...
explicit name supplied -> CC-09: several fixture tools are present ... | calls: []
BUG PRESENT (explicit name ignored)
```

The second request contained the exact tool name in the prompt; the lab still
refused and emitted no tool call.

---

## BUG-04 — Native contract tests missing from Group A (CONFIRMED)

**Root cause.** `scripts/run-tests.py::GROUP_MODULES` never listed
`tests.phase4a.native_tool_contracts`, so the mandatory core suite (Group A)
did not execute the 13 Phase 4C native-tool regression tests. They passed only
when invoked manually.

**Reproduction (unmodified code).**

```
native_tool_contracts in run-tests.py: False
tests collected in native_tool_contracts: 13
```

Baseline Group A collected **119** tests; the contract module contributed
**0**. Manual invocation collected 13 (all passed), proving the module was
functional but unregistered.

**Collection difference.** Before correction: Group A = 119 collected,
contracts = 0 (13 existing manually). After correction (measured at commit
`e76a9ac`, not projected): Group A = **169** collected and passing. The delta is
the registered `native_tool_contracts` classes (6 classes, 45 contract tests as
finally implemented — the initial estimate of 26 was superseded when BUG-03
added `McpSelectionContracts` and `PermissionLifecycleContracts`), the 2 new
`lab_profile` sequential-chain HTTP tests, and the 3 `mcp_interop.AuditEvidence`
tests. An interim run reported 166 because `AuditEvidence` was added to the
module but not yet registered in the runner; the runner listing and a
`TestLoader`-vs-runner audit caught it. No test is counted twice: each module
appears in exactly one group, and the Group B/C/E/F listings were not touched.

---

## Reproduction environment

| Item | Value |
|---|---|
| Commit under test | `baaa7dce109108683351cf3046a71e3eb93ba077` (unmodified) |
| Python | 3.11.2 (project venv) |
| Platform | Linux 6.1.158 x86_64 |
| Method | direct in-process invocation of `LabUpstream.produce` and `unittest` loader |
| Network | none used; all reproduction is local and deterministic |
