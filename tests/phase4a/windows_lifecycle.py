"""Windows process regressions. The shutdown path requires no HTTP client."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import uuid


ROOT = Path(__file__).resolve().parents[2]
# Process-scoped Bypass only: lets unsigned local test scripts run regardless
# of the machine default (Phase 11 Group F). Never changes machine policy.
POWERSHELL = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass"]


@unittest.skipUnless(os.name == "nt", "requires Windows PowerShell")
class WindowsLifecycle(unittest.TestCase):
    def setUp(self):
        self.project = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="gateway lifecycle ")))
        shutil.copytree(ROOT / "windows", self.project / "windows")
        self.state = self.project / "state"
        self.state.mkdir()
        self.pid_file = self.state / "gateway.pid"

    def stop(self):
        return subprocess.run(
            [*POWERSHELL, "-File", str(self.project / "windows" / "STOP-GATEWAY.ps1")],
            capture_output=True, text=True, timeout=18,
        )

    def test_foreign_process_is_left_running(self):
        with subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", "gateway"]) as proc:
            try:
                self.pid_file.write_text(str(proc.pid), encoding="ascii")
                result = self.stop()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Refusing to stop", result.stderr)
                self.assertIsNone(proc.poll())
                self.assertTrue(self.pid_file.is_file())
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)

    def test_dead_pid_is_removed(self):
        with subprocess.Popen([sys.executable, "-c", "pass"]) as child:
            child.wait(timeout=5)
            self.pid_file.write_text(str(child.pid), encoding="ascii")
        result = self.stop()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.pid_file.exists())

    def test_instance_marker_requests_graceful_shutdown(self):
        self.check_instance_shutdown('lab')

    def test_worker_instance_shutdown_reaps_child(self):
        self.check_instance_shutdown('worker')

    def check_instance_shutdown(self, upstream):
        instance = uuid.uuid4().hex
        control = self.state / instance
        control.mkdir()
        log = self.state / "gateway.log"
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "GATEWAY_INSTANCE_DIR": str(control),
               "GATEWAY_LOG_FILE": str(log), "GATEWAY_TOKEN": "non-persistent-test-credential",
               "GATEWAY_PORT": "0", "GATEWAY_HOST": "127.0.0.1", "GATEWAY_UPSTREAM": upstream}
        env.pop("GATEWAY_ADMIN_TOKEN", None)
        with subprocess.Popen([sys.executable, "-m", "gateway"], env=env, cwd=self.project) as proc:
            worker_pid = None
            try:
                deadline = time.monotonic() + 6
                while not (control / "ready").exists() and proc.poll() is None and time.monotonic() < deadline:
                    time.sleep(0.05)
                self.assertTrue((control / "ready").exists())
                identity = subprocess.run(
                    [*POWERSHELL, "-Command",
                     f"$p=Get-Process -Id {proc.pid}; "
                     "@{started=$p.StartTime.ToUniversalTime().Ticks.ToString();executable=$p.Path}"
                     "|ConvertTo-Json -Compress"],
                    capture_output=True, text=True, check=True, timeout=8,
                )
                if upstream == 'worker':
                    import urllib.request
                    # Read the effective ephemeral URL from the gateway's own
                    # operational log; do not assume a fixed port.
                    deadline = time.monotonic() + 5
                    import re
                    match = None
                    while time.monotonic() < deadline:
                        match = re.search(r'listening on (http://127.0.0.1:[0-9]+)', log.read_text())
                        if match:
                            break
                        time.sleep(0.05)
                    self.assertIsNotNone(match)
                    base = match.group(1)
                    def request(path, body=None):
                        data = json.dumps(body).encode() if body else None
                        req = urllib.request.Request(base + path, data=data, headers={
                            'Authorization': 'Bearer non-persistent-test-credential',
                            'Content-Type': 'application/json'})
                        with urllib.request.urlopen(req, timeout=5) as response:
                            return json.load(response)
                    request('/v1/messages', {'model': 'mock-claude-model', 'max_tokens': 64,
                            'messages': [{'role': 'user', 'content': 'hello'}]})
                    worker_pid = request('/health')['upstream']['worker_pid']
                    self.assertIsInstance(worker_pid, int)
                record = json.loads(identity.stdout)
                record.update(pid=proc.pid, instance=instance, port=0)
                self.pid_file.write_text(json.dumps(record), encoding="ascii")
                result = self.stop()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(proc.wait(timeout=4), 0)
                self.assertIn("gateway stopped", log.read_text(encoding="utf-8"))
                self.assertFalse(self.pid_file.exists())
                if worker_pid:
                    check = subprocess.run([*POWERSHELL, '-Command',
                        f'if (Get-Process -Id {worker_pid} -ErrorAction SilentlyContinue) {{ exit 1 }}'],
                        capture_output=True, timeout=8)
                    self.assertEqual(check.returncode, 0, 'owned worker must exit with gateway')
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=5)
                if worker_pid:
                    subprocess.run(["taskkill", "/PID", str(worker_pid), "/T", "/F"],
                                   capture_output=True, timeout=5)
