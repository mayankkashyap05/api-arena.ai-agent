# Phase 4 input — the next smallest experiments

Phase 3 produced a working, tested, mock-backed gateway. The unresolved
questions are no longer about protocol mechanics — they are about
**authorization, clients, and operating systems.**

## Track A — the one that gates everything (cheapest, do first)

1. **Send the questionnaire** (`docs/provider-questionnaire.md`). Only the user
   can decide this. Expected outcome is one of: authorized interface (unblocks
   design), explicit prohibition (closes the Arena track), or silence (remains
   BLOCKED/UNKNOWN).
   - *Precondition*: none. *Cost*: one email. *Blocking*: everything upstream.

## Track B — client reality without Arena (independent)

2. **Claude Code CLI against the mock gateway** (`docs/claude-code-test-plan.md`).
   Smallest valuable experiment: install CLI on a disposable machine, point at
   `127.0.0.1:8787`, confirm text + streaming turns, capture sanitized requests.
   - *Success*: CLI completes a text turn via the gateway with zero external
     model traffic. *Note*: tool-use scenarios against real CC tool names are
     **out of scope** for the mock and require an explicitly authorized upstream.
3. **Windows smoke run**: `start.ps1` → `healthcheck.ps1` on real Windows;
   record `reports/environment.json` equivalent. This converts every ⬜
   Windows column to real evidence (or real failures).
4. **Desktop third-party inference** (`docs/claude-desktop-test-plan.md`),
   including whether the installed build accepts loopback HTTP or demands TLS.

## Track C — hardening / fidelity (optional, valuable)

5. **Token streaming cadence tuning** + explicit heartbeat cadence contract test
   against Claude Code's documented idle watchdog (docs mention streaming idle
   watchdog behavior; verify our 1.5 s heartbeat is comfortably under it).
6. **Fuzz the SSE parser** and the JSON-schema subset; add property tests.
7. **API Anything re-baseline on Node 22** if any reuse is still desired
   (peripheral MCP tool provider only — see reuse decision).

## Track D — explicitly NOT next

- Building any Arena adapter (blocked).
- Browser automation (prohibited).
- Claiming compatibility from mock tests.

## Exit criteria for Phase 4

Either (a) a written Arena determination plus an authorized adapter behind
`Upstream`, or (b) a documented decision to drop the Arena upstream and keep the
gateway as a local, mock/owned-backend harness. Both are legitimate outcomes.
