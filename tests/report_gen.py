"""Runs the full suite once, capturing per-test status/duration into
reports/test-results.json and a markdown rendering. Not a test itself."""
from __future__ import annotations

import io
import json
import os
import sys
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, ROOT)


class RecordingResult(unittest.TextTestResult):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.records = {}
        self._t0 = {}

    def startTest(self, test):
        self._t0[test.id()] = time.monotonic()
        super().startTest(test)

    def _rec(self, test, status, detail=""):
        t = self._t0.get(test.id())
        self.records[test.id()] = {
            "id": test.id(),
            "status": status,
            "duration_s": round(time.monotonic() - t, 3) if t else None,
            "detail": detail,
        }

    def addSuccess(self, test):
        super().addSuccess(test); self._rec(test, "PASS")

    def addFailure(self, test, err):
        super().addFailure(test, err); self._rec(test, "FAIL", self._exc_info_to_string(err, test).strip().splitlines()[-1])

    def addError(self, test, err):
        super().addError(test, err); self._rec(test, "ERROR", self._exc_info_to_string(err, test).strip().splitlines()[-1])

    def addSkip(self, test, reason):
        super().addSkip(test, reason); self._rec(test, "SKIP", reason)


def main():
    loader = unittest.TestLoader()
    suite = loader.discover(os.path.join(ROOT, "tests"), top_level_dir=ROOT)
    stream = io.StringIO()
    runner = unittest.TextTestRunner(stream=stream, resultclass=RecordingResult, verbosity=2)
    result = runner.run(suite)

    recs = list(result.records.values())
    for r in recs:
        if r["status"] == "PASS" and r["duration_s"] and r["duration_s"] > 30:
            r["status"] = "PASS"  # no-op; durations recorded regardless

    summary = {
        "ran": result.testsRun,
        "pass": sum(1 for r in recs if r["status"] == "PASS"),
        "fail": sum(1 for r in recs if r["status"] == "FAIL"),
        "error": sum(1 for r in recs if r["status"] == "ERROR"),
        "skip": sum(1 for r in recs if r["status"] == "SKIP"),
        "ok": result.wasSuccessful(),
        "duration_s": round(sum(r["duration_s"] or 0 for r in recs), 2),
    }
    out = {
        "suite": "phase3-gateway-lab",
        "executed_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "command": "PYTHONPATH=src:. python3 tests/report_gen.py",
        # dynamic environment metadata — never a baked-in distro string (review item F-2)
        "environment": __import__("tests.groups", fromlist=["environment"]).environment(),
        "summary": summary,
        "results": recs,
    }
    os.makedirs(os.path.join(ROOT, "reports"), exist_ok=True)
    with open(os.path.join(ROOT, "reports", "test-results.json"), "w") as f:
        json.dump(out, f, indent=2)

    md = [f"# Phase 3 gateway-lab — test results",
          "",
          f"- Executed: {out['executed_at_utc']}",
          f"- Command: `{out['command']}`",
          f"- Environment: {out['environment']}",
          f"- **Ran {summary['ran']}: {summary['pass']} PASS / {summary['fail']} FAIL / {summary['error']} ERROR / {summary['skip']} SKIP** (suite {'OK' if summary['ok'] else 'FAILED'})",
          "",
          "| Test | Status | Duration (s) | Detail |",
          "|---|---|---|---|"]
    for r in sorted(recs, key=lambda x: x["id"]):
        detail = (r["detail"] or "").replace("|", "\\|")[:120]
        md.append(f"| `{r['id']}` | {r['status']} | {r['duration_s']} | {detail} |")
    md.append("")
    md.append("> A passing mock-backed test establishes gateway-protocol fidelity only. "
              "It does **not** establish Arena compatibility, and no Windows, Claude Code CLI, "
              "or Claude Desktop execution is claimed by this table.")
    with open(os.path.join(ROOT, "reports", "test-results.md"), "w") as f:
        f.write("\n".join(md))
    print(json.dumps(summary))
    sys.exit(0 if summary["ok"] else 1)


if __name__ == "__main__":
    main()
