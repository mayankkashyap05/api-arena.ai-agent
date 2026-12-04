"""Run the automated Phase 4B checks after the ordinary Windows gates pass."""

import argparse
from contextlib import closing, nullcontext
from datetime import datetime, timezone
import http.client
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "reports" / "phase4b"
MODEL = "lab-mock-claude"
PROMPT = {"model": MODEL, "max_tokens": 32, "messages": [{"role": "user", "content": "hello"}]}


def launch(argv, env, cwd, limit, redact=(), *, capture=None, output_limit=6000):
    start = time.monotonic()
    # A detached Windows descendant can inherit a PowerShell capture handle.
    # Keep those files alive until the caller stops that descendant.
    capture_scope = nullcontext(capture) if capture else tempfile.TemporaryDirectory(prefix="arena-command-")
    with capture_scope as directory:
        out, err = Path(directory) / "stdout", Path(directory) / "stderr"
        with out.open("wb") as stdout, err.open("wb") as stderr:
            with subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                  stdout=stdout, stderr=stderr) as child:
                try:
                    child.wait(timeout=limit)
                    status = "PASS" if child.returncode == 0 else "FAIL"
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=4)
                    status = "BLOCKED"

        def read(path):
            value = path.read_text(encoding="utf-8", errors="replace")
            for secret in redact:
                value = value.replace(secret, "[REDACTED]")
            return value[:output_limit]

        return {"status": status, "code": child.returncode, "command": argv, "pid": child.pid,
                "elapsed_s": round(time.monotonic() - start, 3), "stdout": read(out), "stderr": read(err)}


def request(port, path, *, payload=None, credential=None):
    headers = {"Content-Type": "application/json"}
    if credential:
        headers["Authorization"] = "Bearer " + credential
    with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=6)) as conn:
        conn.request("POST" if payload is not None else "GET", path,
                     json.dumps(payload) if payload is not None else None, headers)
        response = conn.getresponse()
        return response.status, json.loads(response.read(1 << 20))


def stream(port, token):
    started = time.monotonic()
    data = dict(PROMPT, stream=True, messages=[{"role": "user", "content": "stream this answer"}])
    frames = []
    with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=6)) as conn:
        conn.request("POST", "/v1/messages", json.dumps(data), {
            "Authorization": "Bearer " + token, "Content-Type": "application/json",
        })
        response = conn.getresponse()
        for _ in range(100):
            line = response.readline(16384).decode("utf-8").strip()
            if line.startswith("event:"):
                event = line[6:].strip()
                frames.append({"event": event, "elapsed_ms": round((time.monotonic() - started) * 1000, 2)})
                if event == "message_stop":
                    break
    ok = response.status == 200 and bool(frames) and frames[0]["event"] == "message_start"
    ok = ok and frames[-1]["event"] == "message_stop"
    deltas = [frame["elapsed_ms"] for frame in frames if frame["event"] == "content_block_delta"]
    return {"status": "PASS" if ok and len(deltas) > 1 and deltas[-1] > deltas[0] else "FAIL",
            "http_status": response.status, "frames": frames, "deltas_ms": deltas}


def native_cli():
    shim = shutil.which("claude.cmd")
    native = shutil.which("claude.exe")
    if not native and shim:
        native = Path(shim).parent / "node_modules/@anthropic-ai/claude-code/bin/claude.exe"
    return str(native) if native and Path(native).is_file() else None


def client_env(port, token, profile, env):
    clean = {k: v for k, v in env.items() if not k.upper().startswith(
        ("ANTHROPIC_", "CLAUDE_", "AWS_", "GOOGLE_", "OPENAI_")
    )}
    clean.update(
        CLAUDE_CONFIG_DIR=str(profile), ANTHROPIC_BASE_URL=f"http://127.0.0.1:{port}",
        ANTHROPIC_AUTH_TOKEN=token, ANTHROPIC_CUSTOM_MODEL_OPTION=MODEL,
        ANTHROPIC_CUSTOM_MODEL_OPTION_NAME="Arena lab deterministic mock",
        CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_AUTOUPDATER="1",
        HTTP_PROXY="http://127.0.0.1:1", HTTPS_PROXY="http://127.0.0.1:1",
        ALL_PROXY="http://127.0.0.1:1", NO_PROXY="127.0.0.1,localhost", API_TIMEOUT_MS="5000",
    )
    return clean


def cli_probe(port, token, work, env):
    native = native_cli()
    if not native:
        return {"status": "BLOCKED", "reason": "native claude.exe was not located"}
    profile, project = work / "cli profile", work / "cli project"
    profile.mkdir()
    project.mkdir()
    clean = client_env(port, token, profile, env)
    result = launch([native, "--bare", "--strict-mcp-config", "--model", MODEL,
                     "--output-format", "json", "-p", "hello"], clean, project, 30, (token,))
    if result["status"] == "PASS" and "deterministic mock" not in result["stdout"]:
        result["status"] = "FAIL"
    return result


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--output-dir", type=Path, required=True)
    out = args.parse_args().output_dir.resolve()
    baseline = json.loads((BASELINE / "EXECUTION_CONTEXT_ORDINARY.json").read_text(encoding="utf-8"))
    network = baseline["network"]
    if baseline["token"]["is_appcontainer"] or any(network[f"NET-{n:02}"]["status"] != "PASS"
                                                  for n in range(4, 9)):
        raise SystemExit("An ordinary PowerShell loopback comparison must pass first.")
    if baseline["acl"]["localappdata"]["status"] != "PASS":
        raise SystemExit("The LOCALAPPDATA dummy ACL gate must pass first.")
    out.mkdir()
    report = {"python": sys.executable, "utc": datetime.now(timezone.utc).isoformat(), "pid": os.getpid()}

    def save():
        (out / "VALIDATION.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("GATEWAY_", "ARENA_GATEWAY_"))}
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8",
               PYTHONPATH=str(ROOT / "src"), PATH=str(Path(sys.executable).parent) + os.pathsep + env["PATH"])
    preflight = out / "same-python-preflight.json"
    report["preflight"] = launch([sys.executable, str(ROOT / "scripts/phase4b-windows-diagnostics.py"),
                                 "--context", "ordinary", "--localappdata", "--output", str(preflight)], env, ROOT, 55)
    save()
    if not preflight.is_file():
        return
    checked = json.loads(preflight.read_text(encoding="utf-8"))
    if (checked["token"]["is_appcontainer"] or checked["network"]["NET-04"]["status"] != "PASS"
            or checked["acl"]["localappdata"]["status"] != "PASS"):
        return

    sys.path.insert(0, str(ROOT / "src"))
    from gateway.tokens import TokenFileError, read_token_file

    with tempfile.TemporaryDirectory(dir=os.environ["LOCALAPPDATA"], prefix="ArenaGatewayLab-") as directory:
        work = Path(directory)
        state = work / "gateway state"
        state.mkdir()
        user_file, admin_file = state / "gateway-token.txt", state / "gateway-admin-token.txt"
        prepare = [sys.executable, str(ROOT / "windows/prepare-tokens.py"), str(user_file), str(admin_file)]
        report["ACL-01_to_04"] = launch([*prepare, "0"], env, ROOT, 10)
        save()
        if report["ACL-01_to_04"]["status"] != "PASS":
            return
        token, admin = read_token_file(user_file), read_token_file(admin_file)
        redact = (token, admin)
        reuse = launch([*prepare, "0"], env, ROOT, 10, redact)
        report["ACL-05_reused"] = reuse["status"] == "PASS" and read_token_file(user_file) == token
        report["ACL-07_separate"] = bool(token and admin and token != admin)
        insecure = state / "dummy-inherited.txt"
        insecure.write_text("dummy-inherited-marker", encoding="ascii")
        try:
            read_token_file(insecure)
            report["ACL-08_inherited_rejected"] = False
        except TokenFileError:
            report["ACL-08_inherited_rejected"] = True
        report["ACL-09_ownership"] = "Different owner was not assigned. Protected owner and explicit entries are in preflight."
        if not all(report[k] for k in ("ACL-05_reused", "ACL-07_separate", "ACL-08_inherited_rejected")):
            save()
            return

        def ps(name):
            script = ROOT / "windows" / f"{name}-GATEWAY.ps1"
            capture = Path(tempfile.mkdtemp(dir=work, prefix=f"{name.lower()}-capture-"))
            return launch(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                           str(script), "-StateDirectory", str(state)], env, ROOT, 35, redact,
                          capture=capture)

        try:
            report["start"] = ps("START")
            save()
            if report["start"]["status"] == "PASS":
                port = int((state / "gateway.port").read_text())
                record = json.loads((state / "gateway.pid").read_text())
                health_status, health = request(port, "/health")
                message_status, message = request(port, "/v1/messages", payload=PROMPT, credential=token)
                report["health"] = {"http_status": health_status, "body": health, "port": port, "process": record,
                                    "log_present": (state / "gateway.log").is_file()}
                report["authenticated_messages"] = {"status": message_status, "body": message}
                save()
                if (health_status == 200 and health.get("is_mock") and message_status == 200):
                    report["powershell_smoke"] = ps("TEST")
                    report["sse"] = stream(port, token)
                    report["cli"] = cli_probe(port, token, work, env)
                    if (state / "gateway.log").is_file():
                        report["gateway_log"] = (state / "gateway.log").read_text(encoding="utf-8")[-5000:]
        except (OSError, ValueError) as exc:
            report["wire_error"] = str(exc)
        finally:
            report["stop"] = ps("STOP")
            save()
        if report.get("start", {}).get("status") == "PASS" and report["stop"]["status"] == "PASS":
            report["restart"] = ps("START")
            try:
                if report["restart"]["status"] == "PASS":
                    port = int((state / "gateway.port").read_text())
                    report["ACL-10_restart_auth"] = request(port, "/v1/messages", payload=PROMPT,
                                                             credential=token)[0] == 200
            except (OSError, ValueError) as exc:
                report["restart_error"] = str(exc)
            finally:
                report["restart_stop"] = ps("STOP")
                save()
        if not (state / "gateway.pid").exists():
            rotation = launch([*prepare, "1"], env, ROOT, 10, redact)
            report["ACL-06_both_rotated"] = (rotation["status"] == "PASS"
                                             and read_token_file(user_file) != token
                                             and read_token_file(admin_file) != admin)
        save()

    report["mcp_probe"] = launch([sys.executable, str(ROOT / "scripts/phase4b-mcp-diagnostics.py"),
                                  "--output", str(out / "MCP_SDK.json")], env, ROOT, 24)
    save()
    report["suite"] = launch([sys.executable, str(ROOT / "scripts/run-tests.py"), "--groups", "ABEF",
                              "--repeat", "1", "--out", str(out / "suite")], env, ROOT, 160)
    save()
    print(out / "VALIDATION.json")


if __name__ == "__main__":
    main()
