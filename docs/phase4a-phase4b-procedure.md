# Phase 4B — proposed procedure

Phase 4A delivered a hardened local gateway with a deterministic mock profile and
verified protocol surfaces. Phase 4B should only proceed where Phase 4A evidence
supports it. Each step names the evidence that would justify it.

## 0. Prerequisites (all must be true)

* Group A suite green on the target OS (Windows: `TEST-GATEWAY.ps1` + `run-tests.py`).
* `reports/phase4a/clean-archive.md` reproduced from the shipped zip in this environment.
* A signed-off decision on which client integration is in scope (CLI, Desktop, MCP only).

## 1. Windows execution pass (closes the largest evidence gap)

1. Extract `arena-phase4a-gateway-lab.zip` on a clean Windows 11 machine, spaces in path.
2. Run START → TEST → STOP; capture `state\gateway.out.log` and the TEST output.
3. Re-run `python scripts\run-tests.py --groups A --repeat 3`.
4. Record: does port fallback work, does the PID identity check refuse a foreign PID,
   does `icacls` succeed outside OneDrive.

**Exit criterion:** `TEST-GATEWAY.ps1` exits 0 and group A is green; results replace
NOT_TESTED with VERIFIED_RUNTIME.

## 2. MCP wiring in a real client

1. Register the fixture server in Claude Code (`.mcp.json`) and Claude Desktop.
2. Verify `fixture_value` appears and returns 42.
3. Then, and only then, enable CC-09/CC-10 through a real client.

**Exit criterion:** an actual client session log showing `tools/list` + `tools/call`.

## 3. Node 22 environment (API Anything, optional)

1. Provide Node ≥ 22.13.0 (nvm-windows / official installer).
2. Run the pinned-commit inspection group C and the disposable execution test.
3. Do **not** add api-anything to the Python gateway's runtime path.

**Exit criterion:** group C execution test passes or is consciously dropped.

## 4. Provider authorization (only if live integration is desired)

1. User submits the provider questionnaire; agent does not contact anyone.
2. A documented public interface for tool-result lifecycles must exist.
3. Until then: no live integration, mock only.

## 5. Regression discipline

* Keep groups A–F separate; never publish a single total.
* Any new fixture scenario needs a group-A regression test and a skip-reason entry.
* Re-run 3× before declaring stability; investigate any flake rather than retrying away.
