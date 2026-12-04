"""Gateway-owned local credentials.

Accepted forms: `Authorization: Bearer <token>` and/or `x-api-key: <token>`.
Both present with different values -> 400 conflicting_credentials.
Gateway tokens are generated with secrets.token_urlsafe and never logged.
Arena credentials are never read, stored or forwarded.
"""
from __future__ import annotations

import hmac
import secrets
from hashlib import sha256
from typing import Iterable, Optional, Tuple

from .errors import GatewayError, auth_conflict, auth_invalid, auth_missing


def generate_token() -> str:
    return "gtw_" + secrets.token_urlsafe(24)


def _ct_equal(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


class Authenticator:
    def __init__(self, tokens: Iterable[str]) -> None:
        self._tokens = [t for t in tokens if t]

    def check(self, headers: dict) -> str:
        """Return an opaque credential scope after validation; raise otherwise.
        `headers` is a case-insensitive mapping."""
        auth = headers.get("authorization")
        key = headers.get("x-api-key")
        bearer: Optional[str] = None
        if auth:
            parts = auth.split(None, 1)
            if len(parts) != 2 or parts[0].lower() != "bearer":
                raise auth_invalid()
            bearer = parts[1].strip()
        if bearer is not None and key is not None and bearer != key:
            raise auth_conflict()
        presented = bearer if bearer is not None else key
        if not presented:
            raise auth_missing()
        if not any(_ct_equal(presented, t) for t in self._tokens):
            raise auth_invalid()
        return sha256(presented.encode()).hexdigest()


def redact(text: str, secrets_: Iterable[str]) -> str:
    """Mask credentials without mangling ordinary log text.

    Only values long enough to be real tokens (>= 12 chars) are replaced
    literally; short test values (e.g. "t") would otherwise match substrings
    inside words like "gateway" and destroy the log. Structured patterns
    (Bearer/x-api-key) are masked regardless of length.
    """
    out = text
    for s in secrets_:
        if s and len(s) >= 12:
            out = out.replace(s, "[REDACTED]")
    # Heuristic masks for anything that looks like a credential
    import re
    out = re.sub(r"(Bearer\s+)[A-Za-z0-9._~+/=-]+", r"\1[REDACTED]", out)
    out = re.sub(r"(x-api-key:\s*)\S+", r"\1[REDACTED]", out, flags=re.I)
    return out
