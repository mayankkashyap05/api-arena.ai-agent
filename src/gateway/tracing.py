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
import threading


_FIELDS = {
    "request_id", "session_hash", "model", "streaming", "scenario", "tool_count",
    "tool_name", "tool_call_id", "schema_validation", "result_accepted",
    "result_is_error", "result_hash", "replayed", "cancelled", "terminal_outcome",
    "error_code",
}


class SanitizedTracer:
    """Append allowlisted JSONL events; no-op when no path is configured."""

    def __init__(self, path: str | os.PathLike | None, *, salt: bytes | None = None):
        self.path = Path(path) if path else None
        self._salt = salt or secrets.token_bytes(32)
        self._lock = threading.Lock()
        self._disabled_after_error = False

    @classmethod
    def from_environment(cls) -> "SanitizedTracer":
        return cls(os.environ.get("GATEWAY_TRACE_FILE"))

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
            "event": str(event)[:48],
        }
        for key, value in fields.items():
            if key not in _FIELDS or value is None:
                continue
            if key in {"request_id", "session_hash", "model", "scenario", "tool_name",
                       "tool_call_id", "schema_validation", "terminal_outcome", "error_code"}:
                record[key] = str(value)[:160]
            elif key in {"streaming", "result_accepted", "result_is_error", "replayed", "cancelled"}:
                record[key] = bool(value)
            elif key == "tool_count":
                record[key] = max(0, min(int(value), 10000))
            elif key == "result_hash":
                record[key] = str(value)[:64]
        try:
            line = json.dumps(record, ensure_ascii=True, separators=(",", ":")) + "\n"
            with self._lock:
                with self.path.open("a", encoding="utf-8", newline="\n") as stream:
                    stream.write(line)
        except OSError:
            # A broken optional trace must never prevent inference or tool
            # continuation. The operator can see the missing file on review.
            self._disabled_after_error = True


def result_digest(payload: dict, is_error: bool) -> str:
    """Hash a canonical result envelope without retaining its content."""
    encoded = json.dumps([payload, bool(is_error)], sort_keys=True,
                         ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
