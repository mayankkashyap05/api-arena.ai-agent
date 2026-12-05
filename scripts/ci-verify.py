#!/usr/bin/env python3
"""Assert a run-tests.py report meets CI evidence standards.

A green Actions job is only meaningful if the groups actually RAN: this check
fails the job when a group is missing, not PASS, or (with --no-skips) has any
skipped test, so silent skips can never masquerade as evidence.

Usage:
  python scripts/ci-verify.py --report ci-report/test-groups.json --groups A --no-skips
"""
from __future__ import annotations

import argparse
import json
import sys


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--report", required=True)
    ap.add_argument("--groups", required=True, help="contiguous group letters that must be PASS")
    ap.add_argument("--no-skips", action="store_true",
                    help="fail when any test in the expected groups was skipped")
    ap.add_argument("--min-tests", default="",
                    help="per-group minimum, e.g. 'A=169,B=9'; guards against a "
                         "platform silently collecting fewer tests than expected")
    args = ap.parse_args()

    minimums = {}
    for item in filter(None, args.min_tests.split(",")):
        letter, _, count = item.partition("=")
        minimums[letter.strip()] = int(count)

    with open(args.report, encoding="utf-8") as f:
        report = json.load(f)
    groups = report.get("groups", {})
    problems = []
    for g in args.groups:
        entry = groups.get(g)
        if entry is None:
            problems.append(f"group {g}: missing from report")
            continue
        status = entry.get("status")
        tests = entry.get("tests", 0)
        failures = len(entry.get("failures", [])) + len(entry.get("errors", []))
        skips = len(entry.get("skips", []))
        print(f"group {g}: status={status} tests={tests} failures={failures} skips={skips}")
        if status != "PASS":
            problems.append(f"group {g}: status is {status}, expected PASS")
        if failures:
            problems.append(f"group {g}: {failures} failures/errors")
        if args.no_skips and skips:
            problems.append(f"group {g}: {skips} skipped tests (not allowed with --no-skips)")
        if tests == 0:
            problems.append(f"group {g}: collected 0 tests")
        minimum = minimums.get(g)
        if minimum is not None and tests < minimum:
            problems.append(f"group {g}: collected {tests} tests, minimum {minimum} "
                            "(collection regression?)")
    if problems:
        for p in problems:
            print(f"CI-VERIFY FAIL: {p}", file=sys.stderr)
        return 1
    print("CI-VERIFY OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
