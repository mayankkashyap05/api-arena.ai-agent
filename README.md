# arena-phase4a-gateway-lab

A **local, loopback-only test gateway** for the Anthropic Messages and OpenAI-compatible
protocols, with a deterministic mock upstream (`claude-code-lab`). It exists to test client
integrations (Claude Code CLI, SDKs, MCP fixtures) without any real provider.

> **This is not Claude, not an Anthropic/Arena model, and not an Arena API.**
> Every reply is produced by a scripted fixture and says so in its first line.

## Quick start (Linux/macOS)

```bash
python3 -m venv .venv && . .venv/bin/activate
PYTHONPATH=src python3 -m gateway --port 8787 --upstream lab --token-file ./token   # create the file first, chmod 600
python3 scripts/run-tests.py --groups AB --repeat 1 --out reports/local-test-run
```

## Quick start (Windows)

See [`windows/README-FIRST.md`](windows/README-FIRST.md).

## Layout

| Path | Contents |
|---|---|
| `src/gateway/` | gateway core (server, state, streaming, protocols, upstreams) |
| `src/gateway/mcp/server.py` | harmless fixture MCP server (one read-only tool) |
| `tests/phase4a/` | stratified suites, groups A–F |
| `tests/legacy_phase3/` | superseded Phase 3 tests, kept for the record (not executed) |
| `scripts/run-tests.py` | grouped runner with skip reasons + flake detection |
| `windows/` | START/STOP/TEST scripts and guides |
| `reports/phase4a/` | acceptance report, reproduction record, group results, CLI results |
| `docs/` | protocol matrix, changes, security assessment, Phase 4B procedure |

## Honest status

Core protocol surface: verified at runtime on Linux with Python 3.13.
Official SDKs: pass. Claude Code CLI 2.1.197: 9 of 12 harness items executed, 3 NOT_TESTED.
Phase 4B exercised the Windows process and direct MCP fixture paths. See
`reports/phase4b/PROJECT_STATUS.md` in the development checkout for the
current Windows evidence and remaining HTTP and client blockers.

Build a portable ZIP with `python scripts/package-release.py <output.zip>`.
The ZIP's `SHA256SUMS` covers each payload file. The sibling
`<output.zip>.sha256` covers the archive. Packaging includes the source,
portable documentation and tests. Runtime state, host reports and archived
source versions stay in the development checkout.

