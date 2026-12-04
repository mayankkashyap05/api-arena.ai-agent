"""Phase 4F integration harness: API Anything (pinned) x project-owned fixture.

Runs the real pinned api-anything CLI (from a local checkout, never from the
network) against the project-owned harmless HTTP fixture in this directory,
then probes its MCP stdio surface with a minimal JSON-RPC client. Everything
stays on loopback; no external service, credential, browser or registry is
used (API_ANYTHING_LOCAL_ONLY=1 and a disposable API_ANYTHING_HOME).

Prerequisites (each checked; missing ones make the run BLOCKED with a reason,
never a silent pass):
  * Node.js >= 22.13.0
  * an api-anything checkout at the pinned commit (API_ANYTHING_DIR or the
    usual discovery paths) whose dist/cli.js is built (`npm ci` runs prepare)

Usage:
  python3 fixtures/local_api/run_integration.py --out evidence.json

Evidence levels produced:
  * CLI execution against the owned fixture (VERIFIED_RUNTIME when it runs)
  * MCP stdio inventory + one scoped operation call
  * request-log verification that the fixture really received the requests
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FIXTURE = os.path.join(ROOT, "fixtures", "local_api", "fixture_server.py")
SPEC_TEMPLATE = os.path.join(ROOT, "fixtures", "local_api", "local-fixture.spec.template.json")
PINNED = "0a2f1c362efb27bc5cc35dc770aff4bf464fbad7"
PINNED_SHORT = "0a2f1c36"
SITE = "local-fixture"


# ------------------------------------------------------------------ helpers
def node_version():
    exe = shutil.which("node")
    if not exe:
        return None, None
    out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=15).stdout.strip()
    return exe, out.lstrip("v")


def version_ok(version, minimum="22.13.0"):
    if not version:
        return False
    def parts(s):
        out = []
        for p in s.split(".")[:3]:
            out.append(int("".join(c for c in p if c.isdigit()) or 0))
        return out
    return parts(version) >= parts(minimum)


def find_checkout():
    candidates = [os.environ.get("API_ANYTHING_DIR", ""),
                  os.path.expanduser("~/review/api-anything"),
                  os.path.expanduser("~/api-anything")]
    for c in candidates:
        if c and os.path.isdir(os.path.join(c, ".git")):
            return c
    return ""


def checkout_head(repo):
    out = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"],
                         capture_output=True, text=True, timeout=20).stdout.strip()
    return out


def run_cli(cli_dir, env, args, timeout=90):
    node, _ = node_version()
    proc = subprocess.run([node, os.path.join(cli_dir, "dist", "cli.js"), *args],
                          capture_output=True, text=True, timeout=timeout, env=env, cwd=cli_dir)
    payload = None
    for line in (proc.stdout or "").splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                parsed = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, dict) and "ok" in parsed:
                payload = parsed   # last machine-readable envelope wins
    return {"argv": args, "exit": proc.returncode, "json": payload,
            "stdout_tail": (proc.stdout or "")[-400:], "stderr_tail": (proc.stderr or "")[-400:]}


# ------------------------------------------------------------------ MCP probe
class McpStdio:
    """Minimal newline-delimited JSON-RPC client for the api-anything MCP server."""

    def __init__(self, cli_dir, env, extra_args):
        node, _ = node_version()
        self.proc = subprocess.Popen([node, os.path.join(cli_dir, "dist", "cli.js"), "mcp", *extra_args],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True, env=env, cwd=cli_dir)
        self._id = 0

    def rpc(self, method, params=None, notify=False):
        self._id += 1
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        if not notify:
            msg["id"] = self._id
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        if notify:
            return None
        deadline = time.time() + 60
        while time.time() < deadline:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError("mcp server closed the stream")
            line = line.strip()
            if not line:
                continue
            try:
                reply = json.loads(line)
            except json.JSONDecodeError:
                continue
            if reply.get("id") == self._id:
                return reply
        raise RuntimeError("mcp reply timeout")

    def close(self):
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()


# ------------------------------------------------------------------ main
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, help="evidence JSON path")
    args = ap.parse_args()

    evidence = {"generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "pinned_commit": PINNED, "site": SITE, "status": "BLOCKED", "reasons": [],
                "checks": {}, "cli_calls": [], "mcp": {}, "request_log": {}}

    node, version = node_version()
    evidence["checks"]["node"] = {"executable": node, "version": version,
                                  "requirement": ">=22.13.0", "ok": version_ok(version)}
    if not version_ok(version):
        evidence["reasons"].append(f"BLOCKED: Node {version} does not satisfy >=22.13.0")
    repo = find_checkout()
    head = checkout_head(repo) if repo else ""
    evidence["checks"]["checkout"] = {"dir": repo, "head": head,
                                      "pinned": PINNED, "ok": bool(repo) and head == PINNED}
    if not repo:
        evidence["reasons"].append("BLOCKED: api-anything checkout not found (set API_ANYTHING_DIR)")
    elif head != PINNED:
        evidence["reasons"].append(f"BLOCKED: checkout HEAD {head[:12]} != pinned {PINNED_SHORT}")
    cli_ready = bool(repo) and os.path.isfile(os.path.join(repo, "dist", "cli.js"))
    evidence["checks"]["dist_built"] = {"ok": cli_ready}
    if repo and not cli_ready:
        evidence["reasons"].append("BLOCKED: dist/cli.js missing; run `npm ci` in the checkout")

    if evidence["reasons"]:
        evidence["status"] = "BLOCKED"
        _write(args.out, evidence)
        print(json.dumps(evidence, indent=2)[:2000])
        return 2

    tmp = tempfile.TemporaryDirectory(prefix="arena-local-fixture-")
    home = os.path.join(tmp.name, "home")
    sites = os.path.join(home, "sites")
    os.makedirs(sites)
    request_log = os.path.join(tmp.name, "fixture-requests.jsonl")

    env = {k: v for k, v in os.environ.items() if not k.startswith("GATEWAY_")}
    env.update({"API_ANYTHING_HOME": home, "API_ANYTHING_LOCAL_ONLY": "1",
                "PYTHONPATH": os.path.join(ROOT, "src"),
                "ARENA_LOCAL_FIXTURE_REQUEST_LOG": request_log})

    # 1. start the owned fixture
    fixture = subprocess.Popen([sys.executable, FIXTURE, "--port", "0",
                                "--request-log", request_log],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True, env=env, cwd=ROOT)
    try:
        line = fixture.stdout.readline()
        info = json.loads(line)
        assert info.get("ok") is True, info
        port = int(info["url"].rsplit(":", 1)[1])
        evidence["fixture"] = {"url": info["url"], "nonce": info["nonce"], "pid": info["pid"]}

        # 2. materialize the owned spec at the real port
        with open(SPEC_TEMPLATE, encoding="utf-8") as f:
            spec = json.load(f)
        raw = json.dumps(spec).replace("__PORT__", str(port))
        spec = json.loads(raw)
        spec["name"] = SITE
        with open(os.path.join(sites, f"{SITE}.json"), "w", encoding="utf-8") as f:
            json.dump(spec, f, indent=2)

        # 3. CLI executions (all against the owned loopback fixture only)
        message = f"hello-{os.urandom(4).hex()}"
        calls = [
            ("health", ["call", SITE, "health", "--max-tier", "1"], "ok"),
            ("value_answer", ["call", SITE, "value", "key=answer", "--max-tier", "1"], "ok"),
            ("echo", ["call", SITE, "echo", f"message={message}", "--max-tier", "1"], "ok"),
            ("value_unknown_key", ["call", SITE, "value", "key=nope", "--max-tier", "1"], "fail"),
            ("unknown_operation", ["call", SITE, "does_not_exist", "--max-tier", "1"], "fail"),
            ("missing_required_arg", ["call", SITE, "value", "--max-tier", "1"], "fail"),
            ("error_propagation", ["call", SITE, "failure", "--max-tier", "1"], "fail"),
        ]
        all_ok = True
        for name, argv, expectation in calls:
            result = run_cli(repo, env, argv)
            result["name"] = name
            result["expectation"] = expectation
            payload = result["json"] or {}
            got_ok = bool(payload.get("ok")) and result["exit"] == 0
            result["matches_expectation"] = got_ok if expectation == "ok" else not got_ok
            result["summary"] = _summarize(payload, result["exit"], info["nonce"], message)
            all_ok = all_ok and result["matches_expectation"]
            evidence["cli_calls"].append(result)
        evidence["checks"]["cli_all_expected"] = all_ok

        # 4. verify the fixture really received the expected requests
        log_entries = []
        if os.path.exists(request_log):
            with open(request_log, encoding="utf-8") as f:
                log_entries = [json.loads(x) for x in f if x.strip()]
        paths = [e["path"] for e in log_entries]
        echo_posts = [e for e in log_entries if e["path"] == "/fixture/echo" and e["method"] == "POST"]
        evidence["request_log"] = {
            "entries": len(log_entries),
            "paths_seen": sorted(set(paths)),
            "expected_paths_present": all(p in paths for p in
                                          ("/health", "/fixture/value", "/fixture/echo", "/fixture/error")),
            "echo_post_body_hashed": bool(echo_posts) and all(e["body_sha256"] for e in echo_posts),
            "no_raw_bodies_logged": all("body" not in e for e in log_entries),
        }
        evidence["checks"]["request_log_verified"] = (
            evidence["request_log"]["expected_paths_present"]
            and evidence["request_log"]["echo_post_body_hashed"])

        # 5. MCP stdio probe, scoped to the owned site
        mcp = McpStdio(repo, env, ["--sites", SITE, "--no-learn"])
        try:
            init = mcp.rpc("initialize", {"protocolVersion": "2025-06-18",
                                          "capabilities": {},
                                          "clientInfo": {"name": "arena-gateway-lab", "version": "0"}})
            evidence["mcp"]["initialize"] = _mcp_result(init)
            mcp.rpc("notifications/initialized", notify=True)
            tools = mcp.rpc("tools/list", {})
            names = [t["name"] for t in (_mcp_result(tools) or {}).get("tools", [])]
            evidence["mcp"]["tool_names"] = names
            evidence["mcp"]["has_management_tools"] = ("call_operation" in names
                                                       and "list_operations" in names)
            listing = mcp.rpc("tools/call", {"name": "list_operations",
                                             "arguments": {"site": SITE}})
            evidence["mcp"]["list_operations"] = _mcp_text(listing)[:600]
            invoked = mcp.rpc("tools/call", {"name": "call_operation",
                                             "arguments": {"site": SITE, "op": "health", "args": {}}})
            text = _mcp_text(invoked)
            evidence["mcp"]["call_operation_health"] = text[:600]
            evidence["mcp"]["call_operation_returned_nonce"] = info["nonce"] in text
            evidence["checks"]["mcp_verified"] = bool(
                evidence["mcp"]["has_management_tools"]
                and evidence["mcp"]["call_operation_returned_nonce"])
        finally:
            mcp.close()

        evidence["status"] = "PASS" if (all_ok and evidence["checks"]["cli_all_expected"]
                                        and evidence["checks"]["request_log_verified"]
                                        and evidence["checks"]["mcp_verified"]) else "FAIL"
    finally:
        fixture.terminate()
        try:
            fixture.wait(timeout=10)
        except subprocess.TimeoutExpired:
            fixture.kill()
        tmp.cleanup()

    _write(args.out, evidence)
    print(json.dumps({"status": evidence["status"],
                      "checks": evidence["checks"],
                      "reasons": evidence["reasons"]}, indent=2))
    return 0 if evidence["status"] == "PASS" else 1


def _mcp_result(reply):
    return (reply or {}).get("result")


def _mcp_text(reply):
    result = _mcp_result(reply) or {}
    parts = []
    for item in result.get("content") or []:
        if isinstance(item, dict) and item.get("type") == "text":
            parts.append(item.get("text", ""))
    return "\n".join(parts) or json.dumps(result)[:400]


def _summarize(payload, exit_code, nonce, message):
    data = payload.get("data")
    summary = {"ok": payload.get("ok"), "class": payload.get("class"),
               "exit": exit_code, "reason": str(payload.get("reason"))[:160]}
    if isinstance(data, dict):
        summary["nonce_matches"] = data.get("nonce") == nonce
        summary["value"] = data.get("value")
        echoed = data.get("echoed")
        summary["echoed_matches"] = (echoed or {}).get("message") == message if isinstance(echoed, dict) else None
    return summary


def _write(path, evidence):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(evidence, f, indent=2)


if __name__ == "__main__":
    raise SystemExit(main())
