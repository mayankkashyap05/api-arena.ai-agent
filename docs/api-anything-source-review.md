# API Anything — source review (VERIFIED_SOURCE, read-only)

- Repository: `https://github.com/goodnight000/api-anything`
- Baseline (pinned): **`0a2f1c362efb27bc5cc35dc770aff4bf464fbad7`** — "Release 0.6.1 (#194)", 2026-12-03
- `git ls-remote` **agrees**: `refs/heads/main` == pinned `HEAD`. There is no
  divergence between the Phase 1 baseline and current upstream at review time.
- Version `0.6.1` · License **MIT** · `engines.node: ">=22.13.0"` · package manager: none declared (plain npm scripts)
- Source size: ~34,800 lines of TypeScript across ~70 `src/` modules
- Dependencies (runtime): `@modelcontextprotocol/sdk`, `node-html-parser`, `playwright-core`, `tldts`, `undici`, `zod`
- Dev: `typescript`, `tsx`, `@biomejs/biome`, `@types/node`
- Scripts: `build` (`tsc -p tsconfig.build.json`), `test` (`node --import tsx --test test/*.test.ts …`), `check`, `lint` (biome), `smoke:pack`, `verify:live`
- Python package: `python/pyproject.toml`, version **0.4.0**, requires Python >=3.9, **zero dependencies**, optional `langchain`/`openai-agents` extras
- Exports (`src/index.ts`): `call`, `callReads`, `batch`, `browser*`, `classify`, `describeOperation`, `addOperation`, `capturePage`, `healOperation`, `learnOperation`, `prepareLink`, `createServer`, `serveStdio`, `pull`, `search`, `shutdown`, `getResult`, `exportSite/listSites/loadSite/saveSite`, spec/schema types
- CLI: `api-anything` → `dist/cli.js`

## What it actually is

`src/mcp.ts:1-10` self-describes: a **stdio MCP server** exposing fixed
meta-tools (list/call operations, results, jobs) plus optional per-site tools;
`src/serve.ts:1-11` is `api-anything serve`: **"the MCP tools over HTTP"** —
MCP-over-Streamable-HTTP at `/mcp`, plain JSON under `/v1`, plus an OpenAPI doc.
`src/spec.ts` / `src/schema.ts` are the **operation specification** schemas
(request/response/trigger/paging definitions). `src/session.ts` is a **per-site
cookie jar and session-value vault** — *not* an LLM conversation session.
`src/secrets.ts` is credential detection/redaction. `src/browser.ts` is a
Playwright-driven browser. There is **no model inference route, no chat/messages
protocol, no SSE response encoder for clients, no LLM session state**.

## The SSE limits (previously reported — CONFIRMED at this revision)

| Limit | Location | Value | Configurable? |
|---|---|---|---|
| Stream idle timeout | `src/stream.ts:13` | `STREAM_IDLE_MS = 3000` | **No** — hard-coded constant, no env override |
| Stream max duration | `src/stream.ts:20` | `STREAM_MAX_MS = 10_000` | **No** — hard-coded; callers may pass a smaller `budgetMs` only |
| Body/stream size cap | `src/http.ts:25` | `MAX_BODY_BYTES = 32 * 1024 * 1024` | **No** |

Transport nuance: these bounds apply to **reads of upstream event streams via
`src/http.ts`** (the client/capture side) and to captured exchanges; the
`serve` HTTP surface answers tool calls as ordinary JSON (`src/serve.ts` send
helpers) and the MCP-over-HTTP surface streams per the MCP SDK. So the limits
are about **how API Anything ingests** an SSE stream, not how it serves one.
The idle bound is explicitly documented at `src/stream.ts:8-12` as "a stream
that sends no event for this long has sent what it has for now … and is read no
further" — i.e. by design it does not hold a 4.5-second-silent stream open.

**Implication for us:** a gateway streaming tokens with >3 s pauses, or a turn
longer than 10 s, cannot be carried by API Anything's current stream reader
without source modification. It also cannot act as an inference gateway at all.

## Execution status in this environment

Node is **v20.20.2**; the package declares **>=22.13.0**. Not installed, not
built, not executed — per instructions and per the runtime requirement.
Static checks (`tests/test_api_anything_static.py`) verify the pinned commit,
version, constants, absence of inference routes, and absence of Arena references.
