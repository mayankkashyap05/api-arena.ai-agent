"""Open an isolated, interactive Claude Code MCP session on ordinary Windows."""

import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
HELPERS = runpy.run_path(str(ROOT / "scripts/phase4b-validate-windows.py"))


def fixture_transcript(profile):
    evidence = []
    for path in (profile / "projects").glob("*/*.jsonl"):
        with path.open(encoding="utf-8", errors="replace") as file:
            for line in file:
                try:
                    message = json.loads(line).get("message") or {}
                except ValueError:
                    continue
                for block in message.get("content") or []:
                    if not isinstance(block, dict):
                        continue
                    if block.get("type") == "tool_use" and "fixture" in block.get("name", ""):
                        evidence.append({"type": "tool_use", "name": block["name"], "id": block["id"]})
                    if block.get("type") == "text" and any(
                        tag in block.get("text", "") for tag in ("CC-07:", "CC-10:")
                    ):
                        evidence.append({"type": "mock_reply", "text": block["text"][:1200]})
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    output = parser.parse_args().output.resolve()
    if output.exists():
        raise SystemExit("The report path already exists.")
    diagnostic = runpy.run_path(str(ROOT / "scripts/phase4b-windows-diagnostics.py"))
    if diagnostic["token_context"]()["is_appcontainer"]:
        raise SystemExit("MCP client validation requires the verified ordinary PowerShell context.")
    if diagnostic["network_tests"]()["NET-04"]["status"] != "PASS":
        raise SystemExit("The loopback gate failed.")
    cli = HELPERS["native_cli"]()
    if not cli:
        raise SystemExit("The native Claude Code executable was not located.")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GATEWAY_")}
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8",
               PATH=str(Path(sys.executable).parent) + os.pathsep + env["PATH"])
    overflow = "tests.phase4a.http_hardening.HttpHardening.test_thread_cap_enforced"
    overflow_repeats = [HELPERS["launch"]([sys.executable, "-m", "unittest", "-v", overflow],
                                           env, ROOT, 18) for _ in range(3)]
    with tempfile.TemporaryDirectory(dir=os.environ["LOCALAPPDATA"], prefix="ArenaGatewayMcp-") as directory:
        work = Path(directory)
        state, project, profile = work / "state", work / "project", work / "profile"
        project.mkdir()
        profile.mkdir()
        (project / "lab-fixture.txt").write_text("Harmless fixture for the two-tool case.\n", encoding="ascii")
        audit = work / "fixture-audit.jsonl"
        fixture = {"type": "stdio", "command": sys.executable,
                   "args": [str(ROOT / "src/gateway/mcp/server.py")],
                   "env": {"ARENA_FIXTURE_AUDIT_FILE": str(audit)}}
        (project / ".mcp.json").write_text(json.dumps({"mcpServers": {"arena-phase4b-fixture": fixture}}),
                                         encoding="utf-8")

        def gateway(action):
            script = ROOT / "windows" / f"{action}-GATEWAY.ps1"
            capture = Path(tempfile.mkdtemp(dir=work, prefix=f"capture-{action.lower()}-"))
            return HELPERS["launch"](["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                                      "-File", str(script), "-StateDirectory", str(state)],
                                     env, ROOT, 35, capture=capture)

        report = {"fixture": fixture, "workspace": str(project), "overload_repeats": overflow_repeats}
        try:
            report["start"] = gateway("START")
            if report["start"]["status"] != "PASS":
                return
            token = (state / "gateway-token.txt").read_text().strip()
            port = int((state / "gateway.port").read_text())
            report["gateway_process"] = json.loads((state / "gateway.pid").read_text())
            status, _ = HELPERS["request"](port, "/v1/messages", payload=HELPERS["PROMPT"], credential=token)
            if status != 200:
                raise RuntimeError(f"Authenticated mock health check failed with HTTP {status}")
            child_env = HELPERS["client_env"](port, token, profile, env)
            argv = [cli, "--model", HELPERS["MODEL"], "--setting-sources", "project",
                    "--permission-mode", "manual", "--tools", "Read,Write,Edit"]
            report["cli_command"] = argv
            print("Approve only arena-phase4b-fixture in this disposable workspace.", flush=True)
            print("Enter: cc-10 call the fixture mcp tool", flush=True)
            print("After the result, enter: use two tools", flush=True)
            print("Then enter /exit to stop the gateway and save evidence.", flush=True)
            with subprocess.Popen(argv, cwd=project, env=child_env) as client:
                report["cli_pid"] = client.pid
                try:
                    report["cli_exit"] = client.wait(timeout=600)
                finally:
                    if client.poll() is None:
                        client.terminate()
                        client.wait(timeout=5)
        finally:
            report["stop"] = gateway("STOP")
            report["fixture_calls"] = [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines()] if audit.exists() else []
            report["fixture_transcript"] = fixture_transcript(profile)
            log = state / "gateway.log"
            if log.exists():
                report["gateway_log"] = log.read_text(encoding="utf-8")[-10000:]
            with output.open("x", encoding="utf-8") as file:
                file.write(json.dumps(report, indent=2) + "\n")
            print(output)


if __name__ == "__main__":
    main()
