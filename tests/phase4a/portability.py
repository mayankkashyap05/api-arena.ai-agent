"""Review item F: portability.

Group A (stdlib). No hard-coded user paths, dynamic environment detection,
Node capability probed (not asserted against a stale bug), PowerShell scripts
statically checked for spaces/port conflicts/PID handling.
"""
from __future__ import annotations

import os
import re
import unittest

from tests.groups import apianything_path, environment, node_ok, node_version


class EnvironmentDetection(unittest.TestCase):
    def test_environment_metadata_is_dynamic(self):
        env = environment()
        self.assertIn("platform", env)
        self.assertIn("python", env)
        self.assertTrue(env["python"].startswith("3."))
        self.assertNotIn("debian", str(env).lower(),
                         "environment metadata must not be a hard-coded distro string")

    def test_node_capability_probed_not_assumed(self):
        """Node support is determined by an actual version check, with a clear result
        either way — never a fixed assertion that fails a modern Node."""
        v = node_version()
        if v is None:
            self.assertFalse(node_ok())
            return
        self.assertIsInstance(v, str)
        self.assertEqual(node_ok(), node_ok(), "probe must be deterministic")
        parts = [int(p) for p in v.split(".")]
        self.assertGreaterEqual(len(parts), 2)

    def test_api_anything_path_discovered_not_hard_coded(self):
        src = ""
        for root, _d, files in os.walk("tests"):
            if "legacy_phase3" in root:
                continue          # superseded modules are kept for the record only
            for f in files:
                if f.endswith(".py") and f not in ("portability.py",):
                    with open(os.path.join(root, f)) as fh:
                        src += fh.read()
        self.assertNotIn("/home/user/review/api-anything", src,
                         "test code must discover the checkout, not hard-code a Linux path")
        # discovery returns '' or a real directory
        p = apianything_path()
        self.assertTrue(p == "" or os.path.isdir(p))


class PowerShellStaticChecks(unittest.TestCase):
    """Static (unexecuted) inspection of the Windows package scripts."""

    DIRS = ("windows",)

    def _scripts(self):
        out = []
        for d in self.DIRS:
            if os.path.isdir(d):
                out += [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith(".ps1")]
        if not out:
            self.skipTest("no PowerShell scripts present")
        return out

    def test_compat_wrappers_delegate_to_windows_package(self):
        """scripts .ps1 files remain only as forwarding shims; real logic lives in windows/."""
        for f in ("start.ps1", "stop.ps1"):
            p = os.path.join("scripts", f)
            if not os.path.isfile(p):
                continue
            with open(p) as fh:
                src = fh.read()
            self.assertIn("windows\\", src, f"{p}: must forward to windows\\")
            self.assertLess(len(src.splitlines()), 10, f"{p}: shims must stay thin")

    def test_ps_scripts_resolve_paths_relative_to_script(self):
        for path in self._scripts():
            with open(path) as fh:
                src = fh.read()
            self.assertIn("$PSScriptRoot", src, f"{path}: resolve paths relative to the script")
            self.assertNotRegex(src, r'[A-Z]:\\Users\\', f"{path}: hard-coded user path")

    def test_start_script_handles_pid_and_port_conflicts(self):
        for path in self._scripts():
            name = os.path.basename(path).upper()
            with open(path) as fh:
                src = fh.read()
            if name.startswith("START"):
                self.assertIn("ExclusiveAddressUse", src, f"{path}: must detect a busy port")
                self.assertIn("$pidFile", src, f"{path}: must write a PID file")
                self.assertIn("StartTime", src, f"{path}: must record process creation time")
                self.assertNotIn("--token $", src.lower(), f"{path}: token must not go in argv")

    def test_stop_script_verifies_pid_identity_before_killing(self):
        for path in self._scripts():
            if not os.path.basename(path).upper().startswith("STOP"):
                continue
            with open(path) as fh:
                src = fh.read()
            self.assertIn("Get-Process", src, f"{path}: must check liveness")
            self.assertIn("StartTime", src, f"{path}: must confirm process creation time")
            self.assertIn("$process.Path", src, f"{path}: must confirm executable identity")
            self.assertNotIn("Stop-Process", src, f"{path}: must request instance-specific shutdown")

    def test_scripts_are_windows_powershell_5_compatible(self):
        """Windows PowerShell 5.1 cannot parse `??` (PS7-only) and treats $args as an
        automatic variable. Either would break the shipped START script on a default
        Windows install, so both are statically forbidden."""
        for path in self._scripts():
            with open(path) as fh:
                src = fh.read()
            self.assertNotIn("??", src, f"{path}: null-coalescing is PowerShell 7 only")
            for line in src.splitlines():
                stripped = line.strip()
                self.assertFalse(stripped.startswith("$args ="),
                                 f"{path}: $args is an automatic variable; use another name")
                self.assertFalse(stripped.startswith("$args+="),
                                 f"{path}: $args is an automatic variable; use another name")

    def test_test_script_honours_persisted_port(self):
        for path in self._scripts():
            if not os.path.basename(path).upper().startswith("TEST"):
                continue
            with open(path) as fh:
                src = fh.read()
            self.assertIn("gateway.port", src,
                          f"{path}: must read the persisted port, not assume 8787")

    def test_launcher_uses_private_token_file_path(self):
        for path in self._scripts():
            if not os.path.basename(path).upper().startswith("START"):
                continue
            with open(path) as fh:
                src = fh.read()
            self.assertIn("prepare-tokens.py", src)
            self.assertIn("--token-file", src)
            self.assertIn("--admin-token-file", src)

    def test_ps_scripts_do_not_change_execution_policy_or_firewall(self):
        banned = ("Set-ExecutionPolicy", "netsh advfirewall", "New-NetFirewallRule")
        for path in self._scripts():
            with open(path) as fh:
                src = fh.read()
            for b in banned:
                self.assertNotIn(b, src, f"{path}: system-wide changes are forbidden ({b})")

    def test_no_hard_coded_ports_in_tests(self):
        try:
            pass
        finally:
            from tests import phase4a  # noqa: F401
        for root, _d, files in os.walk("tests/phase4a"):
            for f in files:
                if f.endswith(".py"):
                    with open(os.path.join(root, f)) as fh:
                        src = fh.read()
                    self.assertNotIn("127.0.0.1" + ":8787", src,
                                     "tests must bind ephemeral ports, not the default 8787")


if __name__ == "__main__":
    unittest.main()
