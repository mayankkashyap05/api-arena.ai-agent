"""Exercise the real Claude Code client with narrowly scoped lab fixtures."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import secrets
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
HELPERS = runpy.run_path(str(ROOT / "scripts/phase4b-validate-windows.py"))
launch = HELPERS["launch"]
client_env = HELPERS["client_env"]
request = HELPERS["request"]
MODEL = HELPERS["MODEL"]
WRITE_FILE = "lab-disposable-write.txt"


def collect(run):
    rows = []
    for line in run.pop("stdout").splitlines():
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            rows.append(item)
    calls, results = [], []
    for row in rows:
        message = row.get("message") or {}
        content = message.get("content") or []
        if not isinstance(content, list):
            continue
        calls.extend(block for block in content if block.get("type") == "tool_use")
        results.extend(block for block in content if block.get("type") == "tool_result")
    final = next((row for row in reversed(rows) if row.get("type") == "result"), {})
    return dict(run, calls=calls, tool_results=results, reply=final.get("result", ""),
                session_id=final.get("session_id"), permission_denials=final.get("permission_denials", []),
                streamed_events=sum(row.get("type") == "stream_event" for row in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    output = parser.parse_args().output_dir.resolve()
    previous = ROOT / "reports/phase4b/ordinary-validation-retry/VALIDATION.json"
    witnessed = json.loads(previous.read_text(encoding="utf-8"))
    if witnessed.get("cli", {}).get("status") != "PASS" or witnessed["health"]["http_status"] != 200:
        raise SystemExit("Verified ordinary Claude Code mock connectivity is required first.")
    cli = HELPERS["native_cli"]()
    if not cli:
        raise SystemExit("Claude Code native executable was not located.")
    output.mkdir()
    report = {"python": sys.executable, "cli": cli}

    def save():
        (output / "NATIVE_CLI.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GATEWAY_")}
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8",
               PATH=str(Path(sys.executable).parent) + os.pathsep + env["PATH"])
    probe = output / "preflight.json"
    report["preflight"] = launch([sys.executable, str(ROOT / "scripts/phase4b-windows-diagnostics.py"),
                                 "--context", "ordinary", "--localappdata", "--output", str(probe)],
                                 env, ROOT, 50)
    save()
    if not probe.is_file():
        return
    readiness = json.loads(probe.read_text(encoding="utf-8"))
    if (readiness["token"]["is_appcontainer"] or readiness["network"]["NET-04"]["status"] != "PASS"
            or readiness["acl"]["localappdata"]["status"] != "PASS"):
        return

    with tempfile.TemporaryDirectory(dir=os.environ["LOCALAPPDATA"], prefix="ArenaGatewayNative-") as directory:
        workspace = Path(directory)
        state = workspace / "state"

        def manager(action, secrets_to_redact=()):
            capture = Path(tempfile.mkdtemp(dir=workspace, prefix="launcher-"))
            script = ROOT / "windows" / f"{action}-GATEWAY.ps1"
            return launch(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                           str(script), "-StateDirectory", str(state)], env, ROOT, 35,
                           secrets_to_redact, capture=capture)

        redact = ()
        try:
            report["start"] = manager("START")
            save()
            if report["start"]["status"] != "PASS":
                return
            token = (state / "gateway-token.txt").read_text().strip()
            redact = (token,)
            port = int((state / "gateway.port").read_text())
            if request(port, "/v1/messages", payload=HELPERS["PROMPT"], credential=token)[0] != 200:
                return
            profile = workspace / "cli-profile"
            profile.mkdir()
            child_env = client_env(port, token, profile, env)

            def ask(project, prompt, tools, permissions, resume=None):
                project.mkdir(exist_ok=True)
                settings = project / "lab-permissions.json"
                settings.write_text(json.dumps({"permissions": permissions}), encoding="utf-8")
                argv = [cli, "--bare", "--strict-mcp-config", "--model", MODEL,
                        "--tools", tools, "--permission-mode", "dontAsk", "--settings", str(settings),
                        "--output-format", "stream-json", "--verbose", "--include-partial-messages"]
                if resume:
                    argv.extend(["--resume", resume])
                return collect(launch([*argv, "-p", prompt], child_env, project, 24, redact, output_limit=120000))

            read_dir = workspace / "native-read"
            read_dir.mkdir()
            nonce = secrets.token_hex(16)
            (read_dir / "lab-fixture.txt").write_text(nonce + "\n", encoding="ascii")
            read_rules = {"allow": ["Read(./lab-fixture.txt)"]}
            read = ask(read_dir, "read the file lab-fixture.txt", "Read", read_rules)
            read["nonce_sha256"] = hashlib.sha256(nonce.encode()).hexdigest()
            read["nonce_in_native_result"] = nonce in json.dumps(read["tool_results"])
            read["nonce_in_mock_continuation"] = nonce in read["reply"] and "CC-04" in read["reply"]
            report["read"] = read
            if read["session_id"] and read["nonce_in_mock_continuation"]:
                report["replay"] = ask(read_dir, "hello", "Read", read_rules, read["session_id"])
            save()

            for approval in ("allow", "deny"):
                project = workspace / ("write-" + approval)
                run = ask(project, "cc-05 create a file", "Write", {
                    approval: [f"Edit(./{WRITE_FILE})"],
                })
                target = project / WRITE_FILE
                run["file_created"] = target.is_file()
                if target.is_file():
                    run["file_text"] = target.read_text(encoding="utf-8", errors="replace")[:300]
                report[f"write_{approval}"] = run
                save()

            chain = workspace / "sequential-read"
            chain.mkdir()
            (chain / "lab-fixture.txt").write_text("NEXT_FIXTURE=zero\n", encoding="ascii")
            second_nonce = secrets.token_hex(16)
            (chain / "lab-fixture-zero.txt").write_text(second_nonce + "\n", encoding="ascii")
            sequential = ask(chain, "sequential chain: read lab-fixture.txt", "Read", {
                "allow": ["Read(./lab-fixture.txt)", "Read(./lab-fixture-zero.txt)"],
            })
            sequential["second_nonce_in_reply"] = second_nonce in sequential["reply"]
            report["sequential"] = sequential
            report["gateway_log"] = (state / "gateway.log").read_text(encoding="utf-8")[-10000:]
            save()
        finally:
            report["stop"] = manager("STOP", redact)
            save()
    print("Native CLI checks recorded. Running the portable core twice.", flush=True)
    report["regression"] = launch([sys.executable, str(ROOT / "scripts/run-tests.py"), "--groups", "A",
                                   "--repeat", "2", "--out", str(output / "suite")], env, ROOT, 190)
    save()
    print(output / "NATIVE_CLI.json")


if __name__ == "__main__":
    main()
