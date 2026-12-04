"""Shared support for the Phase 4F API Anything tests.

The pinned upstream revision and the environment rules live here so the
test modules, the manual harness (fixtures/local_api/run_integration.py)
and the evidence records all agree on one commit.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess

PINNED_COMMIT = "0a2f1c362efb27bc5cc35dc770aff4bf464fbad7"
TEMPLATE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                        "fixtures", "local_api", "local-fixture.spec.template.json")
MIN_NODE = (22, 13, 0)


def node_version():
    exe = shutil.which("node")
    if not exe:
        return "", ""
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return "", ""
    return exe, out.stdout.strip().lstrip("v")


def version_at_least(version, minimum=MIN_NODE):
    if not version:
        return False
    parts = []
    for chunk in version.split(".")[:3]:
        parts.append(int("".join(c for c in chunk if c.isdigit()) or 0))
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts) >= minimum


def checkout_root():
    candidates = [os.environ.get("API_ANYTHING_DIR", ""),
                  os.path.expanduser("~/review/api-anything"),
                  os.path.expanduser("~/api-anything")]
    for c in candidates:
        if c and os.path.isdir(os.path.join(c, ".git")):
            return c
    return ""


def build_spec(port):
    """Materialize the owned spec template for a concrete fixture port."""
    with open(TEMPLATE, encoding="utf-8") as f:
        spec = json.load(f)
    return json.loads(json.dumps(spec).replace("__PORT__", str(port)))
