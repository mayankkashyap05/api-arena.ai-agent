"""Phase 4A test stratification (review item G).

Every test module declares GROUP and SKIP_REASON. Groups are executed
separately so results are never conflated:

  A  core            stdlib only; must pass everywhere
  B  sdk             requires `anthropic` + `openai` pip packages
  C  apianything     requires the api-anything checkout + Node >= 22.13.0
  D  cc-cli          requires the Claude Code CLI + a permitted sandbox
  E  native-mcp      requires a real MCP SDK client
  F  windows         portable assertions; real execution only on Windows
"""
from __future__ import annotations

import importlib.util
import os
import platform
import shutil
import subprocess

GROUPS = {
    "A": "core (stdlib)",
    "B": "sdk interop (anthropic/openai pip packages)",
    "C": "api-anything (optional, Node >= 22.13.0)",
    "D": "claude code cli (optional, sandbox permission)",
    "E": "native mcp sdk client (optional)",
    "F": "windows portability",
}


def has_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def node_version():
    exe = shutil.which("node")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=10).stdout.strip()
        return out.lstrip("v")
    except Exception:
        return None


def node_ok(minimum="22.13.0") -> bool:
    v = node_version()
    if not v:
        return False
    def parts(s):
        out = []
        for p in s.split("."):
            try:
                out.append(int("".join(ch for ch in p if ch.isdigit()) or 0))
            except ValueError:
                out.append(0)
        return out + [0] * (3 - len(out))
    return parts(v) >= parts(minimum)


def environment() -> dict:
    """Dynamically detected environment metadata (review item F)."""
    return {
        "platform": platform.platform(),
        "system": platform.system(),
        "python": platform.python_version(),
        "node": node_version(),
        "node_ok_api_anything": node_ok(),
        "has_anthropic_sdk": has_module("anthropic"),
        "has_openai_sdk": has_module("openai"),
        "has_mcp_sdk": has_module("mcp"),
        "has_claude_cli": shutil.which("claude") is not None,
        "cwd": os.getcwd(),
    }


def apianything_path() -> str:
    """Discovered, never hard-coded (review item F-1)."""
    candidates = [
        os.environ.get("API_ANYTHING_DIR", ""),
        os.path.expanduser("~/review/api-anything"),
        os.path.expanduser("~/api-anything"),
    ]
    for c in candidates:
        if c and os.path.isdir(c):
            return c
    return ""
