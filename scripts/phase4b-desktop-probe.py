"""Hold an ordinary Windows mock gateway open for a manual Desktop check."""

import argparse
from datetime import datetime, timezone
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--repeat-core", action="store_true", help="run the portable core twice after shutdown")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        raise SystemExit("The report path already exists.")
    cli_report = ROOT / "reports/phase4b/ordinary-validation-retry/VALIDATION.json"
    if json.loads(cli_report.read_text(encoding="utf-8")).get("cli", {}).get("status") != "PASS":
        raise SystemExit("The ordinary Windows CLI gate must pass first.")
    probe = runpy.run_path(str(ROOT / "scripts/phase4b-windows-diagnostics.py"))
    if probe["token_context"]()["is_appcontainer"] or probe["network_tests"]()["NET-04"]["status"] != "PASS":
        raise SystemExit("The ordinary Windows loopback gate failed.")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GATEWAY_")}
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8",
               PATH=str(Path(sys.executable).parent) + os.pathsep + env["PATH"])
    with tempfile.TemporaryDirectory(dir=os.environ["LOCALAPPDATA"], prefix="ArenaDesktopLab-") as directory:
        work = Path(directory)
        state, project = work / "state", work / "desktop fixture"
        project.mkdir()
        nonce = secrets.token_hex(16)
        (project / "lab-fixture.txt").write_text(nonce + "\n", encoding="utf-8")
        report = {"workspace": str(project), "nonce_sha256": hashlib.sha256(nonce.encode()).hexdigest()}

        def gateway(action):
            script = ROOT / "windows" / f"{action}-GATEWAY.ps1"
            capture = Path(tempfile.mkdtemp(dir=work, prefix=f"capture-{action.lower()}-"))
            return HELPERS["launch"](["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                                      "-File", str(script), "-StateDirectory", str(state)],
                                     env, ROOT, 35, capture=capture)

        try:
            report["start"] = gateway("START")
            if report["start"]["status"] != "PASS":
                print("Gateway startup failed. The evidence file will contain the error.")
                return
            token_file = state / "gateway-token.txt"
            port = int((state / "gateway.port").read_text())
            status, _ = HELPERS["request"](port, "/v1/messages", payload=HELPERS["PROMPT"],
                                           credential=token_file.read_text().strip())
            if status != 200:
                print(f"Authenticated preflight returned HTTP {status}.")
                return
            report["url"] = f"http://127.0.0.1:{port}"
            report["preflight_http_status"] = status
            report["preflight_utc"] = datetime.now(timezone.utc).isoformat()
            print(f"Gateway URL {report['url']}")
            print(f"Client token file {token_file}")
            print(f"Only use this test workspace {project}")
            input("Leave this window open. Press Enter after the Desktop check and settings restoration. ")
        finally:
            report["stop"] = gateway("STOP")
            log = state / "gateway.log"
            if log.exists():
                report["gateway_log"] = log.read_text(encoding="utf-8")[-14000:]
            with output.open("x", encoding="utf-8") as file:
                file.write(json.dumps(report, indent=2) + "\n")
            print(output)
    if args.repeat_core:
        suite = output.with_suffix("").with_name(output.stem + "-suite")
        print("Running the ordinary portable core twice.", flush=True)
        report["core"] = HELPERS["launch"](
            [sys.executable, str(ROOT / "scripts/run-tests.py"), "--groups", "A",
             "--repeat", "2", "--out", str(suite)], env, ROOT, 190,
        )
        report["core_report"] = str(suite / "test-groups.json")
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
