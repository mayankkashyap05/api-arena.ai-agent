"""Optional, privacy-minimal lifecycle trace for mock tool-flow audits.

Tracing is disabled unless the launcher explicitly supplies
``GATEWAY_TRACE_FILE``. Callers pass only enumerated metadata; this module
never accepts message bodies, system text, credentials, or tool arguments.
Place the trace file inside the gateway's owner-only state directory.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import re
import stat
import weakref
import threading


_FIELDS = {
    "request_id", "session_hash", "model", "streaming", "scenario", "tool_count",
    "tool_name", "tool_call_id", "schema_validation", "result_accepted",
    "result_is_error", "result_hash", "replayed", "cancelled", "terminal_outcome",
    "error_code",
}
_COUNTS = {"tool_count", "message_index", "message_count", "block_count",
           "block_index", "current_result_count", "history_result_count"}
_SHAPE_TYPES = {"text", "tool_use", "tool_result", "thinking", "redacted_thinking",
                "image", "document", "server_tool_use", "other", "string", "empty"}


_LOCKS = weakref.WeakValueDictionary()
_LOCKS_GUARD = threading.Lock()


def _safe_label(value):
    text = str(value)
    if (len(text) > 96 or not re.fullmatch(r"[A-Za-z0-9_.:-]+", text)
            or re.search(r"(?i)(bearer|password|secret|token|cookie|sk-|ghp_)", text)):
        return "hashed_" + hashlib.sha256(text.encode()).hexdigest()[:20]
    return text


class SanitizedTracer:
    """Append allowlisted JSONL events; no-op when no path is configured."""

    def __init__(self, path: str | os.PathLike | None, *, salt: bytes | None = None, max_bytes: int = 1024 * 1024, backups: int = 2):
        self.path = Path(path) if path else None
        self._salt = salt or secrets.token_bytes(32)
        if not 512 <= max_bytes <= 64 * 1024 * 1024 or not 0 <= backups <= 8:
            raise ValueError("trace bounds out of range")
        self.max_bytes, self.backups = max_bytes, backups
        with _LOCKS_GUARD:
            key = str(self.path.absolute()) if self.path else "disabled"
            self._lock = _LOCKS.setdefault(key, threading.Lock())
        self._disabled_after_error = False

    @classmethod
    def from_environment(cls) -> "SanitizedTracer":
        return cls(os.environ.get("GATEWAY_TRACE_FILE"),
                   max_bytes=int(os.environ.get("GATEWAY_TRACE_MAX_BYTES", 1024 * 1024)),
                   backups=int(os.environ.get("GATEWAY_TRACE_BACKUPS", 2)))

    @property
    def enabled(self) -> bool:
        return self.path is not None and not self._disabled_after_error

    def session_hash(self, session_id: str) -> str:
        return hmac.new(self._salt, session_id.encode("utf-8"), hashlib.sha256).hexdigest()[:20]

    def record(self, event: str, **fields) -> None:
        if not self.enabled:
            return
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "event": _safe_label(event),
        }
        for key, value in fields.items():
            if key not in _FIELDS | _COUNTS | {"role", "block_types", "turn_id"} or value is None:
                continue
            if key in {"request_id", "session_hash", "model", "scenario", "tool_name",
                       "tool_call_id", "schema_validation", "terminal_outcome", "error_code", "turn_id"}:
                record[key] = _safe_label(value)
            elif key in {"streaming", "result_accepted", "result_is_error", "replayed", "cancelled"}:
                record[key] = bool(value)
            elif key in _COUNTS:
                try:
                    record[key] = max(0, min(int(value), 10000))
                except (ValueError, TypeError, OverflowError):
                    continue
            elif key == "result_hash":
                record[key] = str(value) if re.fullmatch(r"[0-9a-f]{64}", str(value)) else _safe_label(value)
            elif key == "role":
                record[key] = value if value in ("user", "assistant") else "other"
            elif key == "block_types":
                record[key] = [item if isinstance(item, str) and item in _SHAPE_TYPES
                               else "other" for item in value[:64]]
        try:
            line = json.dumps(record, ensure_ascii=True, separators=(",", ":")) + "\n"
            encoded = line.encode("utf-8")
            if len(encoded) > self.max_bytes:
                return
            with self._lock:
                # Launcher protects the runtime directory/DACL. Never follow
                # symlinks or append to permissive existing Unix trace files.
                if os.name != "nt" and (self.path.parent.stat().st_mode & 0o077):
                    raise OSError("trace requires a private runtime directory")
                paths = [self.path] + [Path(str(self.path) + f".{i}") for i in range(1, self.backups + 1)]
                known_paths = [self.path] + [Path(str(self.path) + f".{i}") for i in range(1, 9)]
                for path in known_paths:
                    if path.is_symlink():
                        raise OSError("trace symlink refused")
                    if path.exists() and (not path.is_file() or
                            (os.name != "nt" and stat.S_IMODE(path.stat().st_mode) & 0o077)):
                        raise OSError("insecure trace file refused")
                for index, path in enumerate(known_paths[1:], 1):
                    if path.exists() and (index > self.backups or path.stat().st_size > self.max_bytes):
                        path.unlink()
                if self.path.exists() and self.path.stat().st_size + len(encoded) > self.max_bytes:
                    if self.backups:
                        paths[-1].unlink(missing_ok=True)
                        for index in range(self.backups - 1, 0, -1):
                            if paths[index].exists():
                                paths[index].replace(paths[index + 1])
                        self.path.replace(paths[1])
                    else:
                        self.path.unlink()
                flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
                created = not self.path.exists()
                fd = os.open(self.path, flags, 0o600)
                with os.fdopen(fd, "ab") as stream:
                    if os.name == "nt":
                        from . import _windows_acl
                        if created:
                            _windows_acl.protect(str(self.path))
                        if not _windows_acl.is_private(stream.fileno()):
                            raise OSError("trace DACL is not private")
                    stream.write(encoded)
        except OSError:
            # A broken optional trace must never prevent inference or tool
            # continuation. The operator can see the missing file on review.
            self._disabled_after_error = True


def result_digest(payload: dict, is_error: bool) -> str:
    """Hash a canonical result envelope without retaining its content."""
    encoded = json.dumps([payload, bool(is_error)], sort_keys=True,
                         ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
