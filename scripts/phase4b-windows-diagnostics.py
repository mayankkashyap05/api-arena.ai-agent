"""Compare local Windows TCP and dummy-file ACL operations across contexts."""

import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import closing


ROOT = Path(__file__).resolve().parents[1]
POWERSHELL = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command"]
BODY = b"arena-loopback-ok"
HTTP = f"HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Length: {len(BODY)}\r\n\r\n".encode() + BODY


def token_context():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    security = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    security.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    security.GetTokenInformation.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    security.IsTokenRestricted.argtypes = [wintypes.HANDLE]
    token = wintypes.HANDLE()
    if not security.OpenProcessToken(kernel.GetCurrentProcess(), 8, ctypes.byref(token)):
        raise ctypes.WinError(ctypes.get_last_error())
    flags = {}
    try:
        flags["is_restricted_token"] = bool(security.IsTokenRestricted(token))
        for name, kind in (("is_appcontainer", 29), ("is_elevated", 20)):
            value, length = wintypes.DWORD(), wintypes.DWORD()
            ok = security.GetTokenInformation(
                token, kind, ctypes.byref(value), ctypes.sizeof(value), ctypes.byref(length)
            )
            flags[name] = bool(value.value) if ok else None
    finally:
        kernel.CloseHandle(token)
    return flags


def error_data(exc):
    return {"status": "FAIL", "winerror": getattr(exc, "winerror", None),
            "errno": getattr(exc, "errno", None), "error": str(exc)}


def python_client(port):
    try:
        with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=2)) as connection:
            connection.request("GET", "/")
            response = connection.getresponse()
            body = response.read()
            return {"status": "PASS" if response.status == 200 and body == BODY else "FAIL",
                    "response": body.decode("ascii", errors="replace")}
    except OSError as exc:
        return error_data(exc)


def run_child(command, *, deadline=5, env=None):
    start = time.monotonic()
    try:
        with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, env=env, text=True, encoding="utf-8",
                              errors="replace") as process:
            try:
                stdout, stderr = process.communicate(timeout=deadline)
                value = {"exit_code": process.returncode, "stdout": stdout.strip(), "stderr": stderr.strip()}
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2)
                value = {"status": "BLOCKED", "error": f"deadline of {deadline}s exceeded"}
            value["pid"] = process.pid
    except OSError as exc:
        value = error_data(exc)
    return dict(value, command=command, duration_s=round(time.monotonic() - start, 3))


def with_json_output(result):
    if result.get("stdout"):
        try:
            return {**result, **json.loads(result["stdout"])}
        except (ValueError, TypeError):
            pass
    return result


def network_tests():
    cases = {}
    address = None
    listener = None
    finished = threading.Event()
    accept_thread = None
    accepted = []

    def record(test, command, action):
        start = time.monotonic()
        try:
            value = action() or {"status": "PASS"}
        except OSError as exc:
            value = error_data(exc)
        cases[test] = dict(value, command=command, duration_s=round(time.monotonic() - start, 3))
        return cases[test]["status"] == "PASS"

    def create():
        nonlocal listener
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    def bind():
        nonlocal address
        listener.bind(("127.0.0.1", 0))
        address = listener.getsockname()

    def serve():
        while not finished.is_set():
            try:
                connection, peer = listener.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            with connection:
                accepted.append(peer[0])
                try:
                    connection.settimeout(1)
                    if connection.recv(4096):
                        connection.sendall(HTTP)
                except OSError:
                    pass

    def thread_client():
        response = {}
        client = threading.Thread(target=lambda: response.update(python_client(address[1])), daemon=True)
        client.start()
        client.join(timeout=3)
        return response or {"status": "BLOCKED", "error": "worker thread deadline exceeded"}

    def subprocess_client(test, command, json_output=False):
        result = run_child(command)
        if json_output:
            result = with_json_output(result)
        elif result.get("exit_code") == 0 and result.get("stdout") == BODY.decode():
            result.update(status="PASS", response=result["stdout"])
        result.setdefault("status", "FAIL")
        cases[test] = result

    try:
        if (record("NET-01", "socket.socket(AF_INET, SOCK_STREAM)", create)
                and record("NET-02", 'socket.bind(("127.0.0.1", 0))', bind)
                and record("NET-03", "socket.listen(8)", lambda: listener.listen(8))):
            listener.settimeout(0.2)
            accept_thread = threading.Thread(target=serve, daemon=True)
            accept_thread.start()
            record("NET-04", "thread: http.client.HTTPConnection loopback GET /", thread_client)
            port = address[1]
            url = f"http://127.0.0.1:{port}/"
            subprocess_client("NET-05", [sys.executable, str(Path(__file__).resolve()),
                                         "--python-client", str(port)], json_output=True)
            ps_tcp = (
                "$ErrorActionPreference='Stop'; $c=[Net.Sockets.TcpClient]::new(); "
                "try { "
                f"$task=$c.ConnectAsync('127.0.0.1',{port}); "
                "if (!$task.Wait(2000)) { throw 'Connect deadline exceeded' }; "
                "$s=$c.GetStream(); $s.ReadTimeout=2000; "
                "$bytes=[Text.Encoding]::ASCII.GetBytes(\"GET / HTTP/1.0`r`n`r`n\"); "
                "$s.Write($bytes,0,$bytes.Length); $reader=[IO.StreamReader]::new($s); "
                "$body=($reader.ReadToEnd() -split \"`r`n`r`n\",2)[1]; "
                "@{status=$(if ($body -eq 'arena-loopback-ok') {'PASS'} else {'FAIL'});"
                "response=$body}|ConvertTo-Json -Compress "
                "} catch { $e=$_.Exception; while($e.InnerException){$e=$e.InnerException}; "
                "@{status='FAIL';error=$e.Message;winerror=$e.NativeErrorCode}|ConvertTo-Json -Compress "
                "} finally {$c.Dispose()}"
            )
            subprocess_client("NET-06", [*POWERSHELL, ps_tcp], json_output=True)
            curl = shutil.which("curl.exe")
            if curl:
                subprocess_client("NET-07", [curl, "-q", "--noproxy", "*", "--silent", "--show-error",
                                             "--connect-timeout", "2", "--max-time", "3", url])
            else:
                cases["NET-07"] = {"status": "BLOCKED", "error": "curl.exe not available"}
            ps_http = ("[Net.WebRequest]::DefaultWebProxy=$null; "
                       f"Invoke-RestMethod -Uri '{url}' -TimeoutSec 2 -ErrorAction Stop")
            subprocess_client("NET-08", [*POWERSHELL, ps_http])
            query = (f"Get-NetTCPConnection -State Listen -LocalAddress 127.0.0.1 -LocalPort {port} "
                     "-ErrorAction Stop | Select-Object LocalAddress,LocalPort,OwningProcess "
                     "| ConvertTo-Json -Compress")
            cases["listener_os_query"] = with_json_output(run_child([*POWERSHELL, query]))
    finally:
        finished.set()
        if accept_thread:
            accept_thread.join(timeout=2)
        if listener:
            listener.close()
        if address:
            def verify_closed():
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as check:
                    check.bind(address)
                return {"status": "PASS", "closed_listener_fd": listener.fileno(),
                        "owning_pid": os.getpid(), "accepted_count": len(accepted)}

            record("NET-10", "close owned listener and bind a fresh socket to the same address", verify_closed)
    for test in ("NET-04", "NET-05", "NET-06", "NET-07", "NET-08"):
        cases.setdefault(test, {"status": "BLOCKED", "error": "listener prerequisites failed"})
    for case in cases.values():
        case.setdefault("pid", os.getpid())
        case.setdefault("listener", address)
        case.setdefault("winerror", None)
    return cases


def acl_tests(include_localappdata):
    # Use the code's actual Win32 ACL functions with a disposable non-secret marker.
    sys.path.insert(0, str(ROOT / "src"))
    from gateway._windows_acl import is_private, protect

    areas = {"project_runtime": ROOT / "state" if (ROOT / "state").is_dir() else ROOT,
             "temp": Path(tempfile.gettempdir())}
    if include_localappdata:
        local = os.environ.get("LOCALAPPDATA")
        if local:
            areas["localappdata"] = Path(local)
    cases = {}
    for name, parent in areas.items():
        start = time.monotonic()
        case = {"parent": str(parent), "status": "FAIL"}
        try:
            with tempfile.TemporaryDirectory(dir=parent, prefix="arena-acl-probe-") as directory:
                marker = Path(directory) / "dummy.txt"
                marker.write_bytes(b"acl-probe")
                query = (
                    "$ErrorActionPreference='Stop'; "
                    "$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value; "
                    "$a=[IO.File]::GetAccessControl($env:ARENA_ACL_PROBE); "
                    "$d=[IO.Directory]::GetAccessControl((Split-Path -Parent $env:ARENA_ACL_PROBE)); "
                    "$owner=$a.GetOwner([Security.Principal.SecurityIdentifier]).Value; "
                    "$dirOwner=$d.GetOwner([Security.Principal.SecurityIdentifier]).Value; "
                    "$rules=@($a.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier]) "
                    "| ForEach-Object { @{ trustee=$(if ($_.IdentityReference.Value -eq $sid) {'current-user'} "
                    "elseif ($_.IdentityReference.Value -match '^S-1-(5-18|5-32-544|3-4)$') "
                    "{$_.IdentityReference.Value} elseif ($_.IdentityReference.Value -match '^S-1-15-') "
                    "{'appcontainer-principal'} else {'other-principal'}); "
                    "type=$_.AccessControlType.ToString(); rights=$_.FileSystemRights.ToString(); inherited=$_.IsInherited } }); "
                    "@{current_user_sid=$sid; file_owner_matches_user=($owner -eq $sid); "
                    "directory_owner_matches_user=($dirOwner -eq $sid); protected=$a.AreAccessRulesProtected; "
                    "directory_protected=$d.AreAccessRulesProtected; entries=$rules}|ConvertTo-Json -Depth 5 -Compress"
                )
                env = dict(os.environ, ARENA_ACL_PROBE=str(marker))
                with marker.open("rb") as file:
                    case["inherited_acl_accepted"] = is_private(file.fileno())
                case["before"] = with_json_output(run_child([*POWERSHELL, query], env=env))
                try:
                    protect(str(marker))
                    case["protect_call_returned_success"] = True
                except OSError as exc:
                    case["protect_call"] = error_data(exc)
                case["after"] = with_json_output(run_child([*POWERSHELL, query], env=env))
                with marker.open("r+b") as file:
                    case["verified_owner_only"] = is_private(file.fileno())
                    case["read_marker"] = file.read() == b"acl-probe"
                    file.write(b"!")
                    case["write_succeeded"] = True
                managed_acl = (
                    "$ErrorActionPreference='Stop'; $path=$env:ARENA_ACL_PROBE; "
                    "$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User; "
                    "$d=[Security.AccessControl.FileSecurity]::new(); "
                    "$d.SetAccessRuleProtection($true,$false); "
                    "$d.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid,'FullControl','Allow')); "
                    "[IO.File]::SetAccessControl($path,$d); "
                )
                managed_marker = Path(directory) / "dotnet-dummy.txt"
                managed_marker.write_bytes(b"acl-probe")
                managed_env = dict(env, ARENA_ACL_PROBE=str(managed_marker))
                case["dotnet_comparison"] = with_json_output(
                    run_child([*POWERSHELL, managed_acl + query], env=managed_env)
                )
                with managed_marker.open("rb") as file:
                    case["dotnet_verified_owner_only"] = is_private(file.fileno())
                managed_marker.unlink()
                marker.unlink()
                case["delete_succeeded"] = not marker.exists()
                if case["verified_owner_only"] and not case["inherited_acl_accepted"]:
                    case["status"] = "PASS"
                elif case.get("protect_call_returned_success"):
                    case["error"] = "ACL update returned success without a verifiable owner-only DACL"
            case["directory_cleaned"] = not Path(directory).exists()
        except OSError as exc:
            case["operation_error"] = error_data(exc)
        case["duration_s"] = round(time.monotonic() - start, 3)
        cases[name] = case
    if "localappdata" not in cases:
        cases["localappdata"] = {"status": "BLOCKED", "error": "requires a context allowed to write under LOCALAPPDATA"}
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", choices=["codex", "approved-codex", "ordinary"], default="codex")
    parser.add_argument("--localappdata", action="store_true", help="include a disposable LOCALAPPDATA ACL fixture")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--network-only", action="store_true")
    parser.add_argument("--python-client", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.python_client:
        print(json.dumps(dict(python_client(args.python_client), token=token_context())))
        return
    report = {"context": args.context, "pid": os.getpid(), "python": sys.executable,
              "version": sys.version.split()[0], "token": token_context(),
              "command": [sys.executable, *sys.argv], "utc": datetime.now(timezone.utc).isoformat()}
    report["network"] = network_tests()
    if not args.network_only:
        report["acl"] = acl_tests(args.localappdata)
    output = json.dumps(report, indent=2)
    if args.output:
        with args.output.open("x", encoding="utf-8") as file:
            file.write(output + "\n")
        print(args.output)
    else:
        print(output)


if __name__ == "__main__":
    main()
