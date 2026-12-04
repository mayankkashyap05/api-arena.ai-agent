"""Locate where the Windows MCP SDK lifecycle stops."""

import argparse
import faulthandler
import importlib.metadata
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "src" / "gateway" / "mcp" / "server.py"


def stage(name, **data):
    print(json.dumps({"stage": name, "pid": os.getpid(), "time": time.monotonic(), **data}), flush=True)


def exercise(kind):
    def observe_socket(event, args):
        if event in {"socket.bind", "socket.connect"}:
            stage(event, address=str(args[1]))

    sys.addaudithook(observe_socket)
    faulthandler.dump_traceback_later(3)
    try:
        if kind == "socketpair":
            stage("before_socketpair")
            left, right = socket.socketpair()
            with left, right:
                left.settimeout(1)
                right.sendall(b"mcp-probe")
                stage("socketpair_received", marker_matches=left.recv(32) == b"mcp-probe")
            return

        import asyncio

        async def probe():
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client

            cwd = str(ROOT)
            env = {"PYTHONPATH": str(ROOT / "src"), "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
            stage("before_transport", child_command=[sys.executable, str(FIXTURE)], cwd=cwd, child_env=env)
            parameters = StdioServerParameters(command=sys.executable, args=[str(FIXTURE)], cwd=cwd, env=env)
            async with stdio_client(parameters) as (reader, writer):
                stage("transport_started")
                async with ClientSession(reader, writer) as session:
                    stage("before_initialize")
                    initialized = await session.initialize()
                    stage("initialized", protocol=initialized.protocolVersion)
                    tools = await session.list_tools()
                    names = [tool.name for tool in tools.tools]
                    assert "fixture_value" in names
                    stage("tools_listed", tools=names)
                    value = await session.call_tool("fixture_value", {"key": "answer"})
                    assert not value.isError
                    result = json.loads(value.content[0].text)
                    assert result == {"key": "answer", "value": 42}
                    stage("tool_returned", result=result)
                stage("session_closed")
            stage("transport_closed")

        stage("before_event_loop")
        with asyncio.Runner() as runner:
            loop = runner.get_loop()
            stage("event_loop_ready", loop=type(loop).__name__)
            if kind == "sdk":
                runner.run(probe())
        stage("event_loop_closed")
    finally:
        faulthandler.cancel_dump_traceback_later()


def run_probe(kind):
    command = [sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "--worker", kind]
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="arena-mcp-probe-") as temporary:
        directory = Path(temporary)
        stdout, stderr = directory / "stdout.txt", directory / "stderr.txt"
        with stdout.open("wb") as output, stderr.open("wb") as errors:
            with subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                                  stdout=output, stderr=errors) as process:
                try:
                    process.wait(timeout=6)
                    status = "PASS" if process.returncode == 0 else "FAIL"
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=2)
                    status = "BLOCKED"
        return {"status": status, "pid": process.pid, "command": command, "exit_code": process.returncode,
                "duration_s": round(time.monotonic() - started, 3),
                "stages": [json.loads(line) for line in stdout.read_text(encoding="utf-8").splitlines()],
                "stderr": stderr.read_text(encoding="utf-8", errors="replace")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", choices=("socketpair", "asyncio", "sdk"), help=argparse.SUPPRESS)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.worker:
        exercise(args.worker)
        return
    try:
        version = importlib.metadata.version("mcp")
    except importlib.metadata.PackageNotFoundError:
        version = None
    report = {"python": sys.executable, "mcp_version": version, "cwd": str(ROOT),
              "socketpair": run_probe("socketpair"), "asyncio": run_probe("asyncio")}
    report["sdk"] = run_probe("sdk") if version else {"status": "BLOCKED", "reason": "SDK absent"}
    content = json.dumps(report, indent=2)
    if args.output:
        with args.output.open("x", encoding="utf-8") as file:
            file.write(content + "\n")
        print(args.output)
    else:
        print(content)


if __name__ == "__main__":
    main()
