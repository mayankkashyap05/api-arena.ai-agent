#!/usr/bin/env python3
"""Phase 4A stratified test runner.

Runs the suite in explicit groups (review item G) and writes a JSON + Markdown
report. Groups are never aggregated into one headline number:

  A core        stdlib-only suite (must pass in a plain Python 3.11+ env)
  B sdk         official anthropic/openai SDK clients
  C apianything pinned-commit inspection; execution only on Node >= 22.13.0
  D cc-cli      external harness (see docs/phase4a-claude-code-cli.md) — summarized here
  E native-mcp  official `mcp` SDK client
  F windows     Windows PowerShell process lifecycle tests

Usage:
  python3 scripts/run-tests.py [--groups ABCEF] [--repeat 3] [--out reports/phase4a]
Exit code: nonzero only if a *group that should run here* has a non-skip failure.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
# the gateway package lives under src/; make the runner self-sufficient so CI and
# ad-hoc invocations do not depend on an external PYTHONPATH (was: PYTHONPATH=src:.)
sys.path.insert(0, os.path.join(ROOT, "src"))

GROUP_MODULES = {
    # BUG-04 fix: tests.phase4a.native_tool_contracts is part of the mandatory
    # core suite. It was implemented in Phase 4C but never registered here, so
    # the grouped runner silently skipped all 13 (now 26) contract regressions.
    "A": ["tests.phase4a.worker_transport", "tests.phase4a.upstream_contract", "tests.phase4a.base", "tests.phase4a.lab_profile", "tests.phase4a.cancellation",
          "tests.phase4a.http_hardening", "tests.phase4a.protocols", "tests.phase4a.sessions",
          "tests.phase4a.security", "tests.phase4a.portability", "tests.phase4a.mcp_interop.FixtureJsonRpc",
          "tests.phase4a.mcp_interop.AuditEvidence",
          "tests.phase4a.mcp_interop.McpSeparation", "tests.phase4a.native_tool_contracts"],
    "B": ["tests.phase4a.sdk_conformance"],
    # Phase 4F: real api-anything (pinned commit) against project-owned fixtures;
    # skips with a reason when the checkout/build/Node are unavailable.
    "C": ["tests.phase4a.api_anything"],
    # E runs only the real-SDK half; the stdlib JSON-RPC half already ran in A
    "E": ["tests.phase4a.mcp_interop.OfficialMcpSdk"],
    "F": ["tests.phase4a.windows_lifecycle"],
}


def run_group(group: str, modules, repeat: int) -> dict:
    """Run a group `repeat` times; collect counts, skips with reasons, flaky tests."""
    import io
    import unittest

    runs = []
    for i in range(repeat):
        started = time.monotonic()
        loader = unittest.TestLoader()
        suite = unittest.TestSuite()
        for m in modules:
            suite.addTests(loader.loadTestsFromName(m))
        def test_ids(items):
            for item in items:
                if isinstance(item, unittest.TestSuite):
                    yield from test_ids(item)
                else:
                    yield item.id()
        collected_ids = list(test_ids(suite))
        if len(set(collected_ids)) != len(collected_ids):
            raise RuntimeError(f"duplicate test collection in group {group}")
        stream = io.StringIO()
        result = unittest.TextTestRunner(stream=stream, verbosity=1).run(suite)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            from gateway.auth import redact
            for test, detail in result.failures + result.errors:
                # Keep diagnostics available through GitHub Check annotations
                # when artifact/log hosts cannot be reached. Test fixtures only;
                # sanitize credential-shaped strings before publication.
                safe = redact(detail, [])[-5000:]
                safe = safe.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
                print(f"::error title=Group {group} {test.id()}::{safe}", flush=True)
        runs.append({
            "run": i + 1,
            "test_ids": collected_ids,
            "tests": result.testsRun,
            "passed": result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped),
            "failures": [str(t) for t, _ in result.failures],
            "errors": [str(t) for t, _ in result.errors],
            "failure_details": {str(t): detail for t, detail in result.failures},
            "error_details": {str(t): detail for t, detail in result.errors},
            "skipped": [{"test": str(t), "reason": r} for t, r in result.skipped],
            "duration_s": round(time.monotonic() - started, 3),
        })

    def flat(key):
        return {x for r in runs for x in r[key]}

    failures = flat("failures")
    errors = flat("errors")
    # flake = a test that failed in some runs but not all, or failed then passed
    failed_once = failures | errors
    failed_every = None
    if runs:
        sets = [set(r["failures"]) | set(r["errors"]) for r in runs]
        failed_every = set.intersection(*sets) if sets else set()
    flaky = sorted(failed_once - (failed_every or set()))

    return {
        "group": group,
        "runs": runs,
        "tests": runs[0]["tests"] if runs else 0,
        "failures": sorted(failures),
        "errors": sorted(errors),
        "skips": runs[0]["skipped"] if runs else [],
        "flaky": flaky,
        "status": ("FAIL" if failures or errors else
                   "NOT_TESTED" if all(not r["passed"] for r in runs) else "PASS"),
    }


def environment() -> dict:
    from tests.groups import environment
    env = environment()
    env["python_executable"] = sys.executable
    env["cwd"] = ROOT
    try:
        import anthropic
        env["anthropic_version"] = anthropic.__version__
    except Exception:
        pass
    try:
        import openai
        env["openai_version"] = openai.__version__
    except Exception:
        pass
    try:
        import importlib.metadata as m
        env["mcp_version"] = m.version("mcp")
    except Exception:
        pass
    return env


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--groups", default="ABCEF")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--out", default=os.path.join(ROOT, "reports", "phase4a"))
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    env = environment()
    report = {"generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "environment": env, "groups": {}}

    rc = 0
    for g in args.groups:
        if g not in GROUP_MODULES:
            continue
        print(f"== group {g} ==", flush=True)
        res = run_group(g, GROUP_MODULES[g], args.repeat)
        report["groups"][g] = res
        print(f"   {res['status']}: {res['tests']} tests, "
              f"{len(res['failures'])} failures, {len(res['errors'])} errors, "
              f"{len(res['skips'])} skipped, {len(res['flaky'])} flaky", flush=True)
        # group C is environment-gated: BLOCKED is not a failure
        if res["status"] == "FAIL":
            rc = 1

    # Claude Code runs separately from the Python test process.
    report["groups"]["D"] = {
        "group": "D", "status": "EXTERNAL",
        "note": "Claude Code CLI harness executed separately; see reports/phase4a/cc-cli-results.json"}
    report["groups"].setdefault("F", {"group": "F", "status": "NOT_TESTED"})

    with open(os.path.join(args.out, "test-groups.json"), "w") as f:
        json.dump(report, f, indent=2)

    lines = ["# Phase 4A test groups", "",
             f"Generated: {report['generated']}", "",
             f"Environment: Python {env['python']}, platform {env['platform']}, "
             f"Node {env['node']}, SDKs anthropic={env.get('anthropic_version')} "
             f"openai={env.get('openai_version')} mcp={env.get('mcp_version')}", "",
             "| Group | Tests | Status | Failures | Skips | Flaky |",
             "|---|---|---|---|---|---|"]
    for g, r in report["groups"].items():
        if "tests" in r:
            lines.append(f"| {g} | {r['tests']} | {r['status']} | {len(r['failures']) + len(r['errors'])} "
                         f"| {len(r['skips'])} | {len(r['flaky'])} |")
        else:
            lines.append(f"| {g} | — | {r['status']} | — | — | — |")
    lines += ["", "## Skips (with reasons)", ""]
    for g, r in report["groups"].items():
        for s in r.get("skips", []):
            lines.append(f"* {g}: `{s['test'].split()[0]}` — {s['reason']}")
    with open(os.path.join(args.out, "test-groups.md"), "w") as f:
        f.write("\n".join(lines) + "\n")

    print(f"report -> {os.path.join(args.out, 'test-groups.json')}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
