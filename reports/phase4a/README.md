# Phase 4A deliverables index

| # | Deliverable | Path | Status |
|---|---|---|---|
| 1 | Source | `src/gateway/` | rewritten/verified |
| 2 | Baseline report | `baseline-test-run.txt`, `baseline-test-run-after-sdk-install.txt` | preserved |
| 3 | Review reproduction | `review-reproduction.json` | A–G reproduced |
| 4 | Bug-fix report | `bug-fix-report.md` | 9 defects incl. one found via real CLI |
| 5 | Regression report | `regression-report.md`, `test-groups.json/md` | 130 tests ×3, 0 flaky |
| 6 | Compatibility matrix | `../../docs/supported-features.md` | per-feature evidence codes |
| 7 | CC mock profile | `src/gateway/upstream/lab.py`, `../../docs/mock-scenarios.md` | CC-01…CC-12 |
| 8 | CC CLI results | `cc-cli-results.json`, `cc-cli-artifacts/` | 9 PASS / 3 NOT_TESTED |
| 9 | MCP interop report | `mcp-interop-report.md` | fixture + real SDK; client NOT_TESTED |
| 10 | Windows package | `../../windows/` | static-verified, execution NOT_TESTED |
| 11 | Security assessment | `../../docs/phase4a-security-assessment.md` | threat model + residual risks |
| 12 | Clean-archive results | `clean-archive.md` | group A green from clean extract |
| 13 | Remaining blockers | `remaining-blockers.md` | 8 tracked items |
| 14 | Phase 4B procedure | `../../docs/phase4a-phase4b-procedure.md` | gated steps |
| 15 | SHA-256 | `../../SHA256SUMS` | archive + key files |
| — | Acceptance report | `acceptance-report.md` | per-issue contract (A–G) |

**Mock identity statement (applies to all reports):** replies are produced by a
deterministic fixture. This project provides no Arena reasoning and no operational
Arena API; it never contacts a real model or provider.
