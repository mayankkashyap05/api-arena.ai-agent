"""Local token handling (Phase 4A).

Tokens are generated with secrets.token_urlsafe and may be supplied through:
  * GATEWAY_TOKEN / GATEWAY_ADMIN_TOKEN environment variables,
  * a file via --token-file (preferred over argv; argv is world-readable on
    some systems),
  * --token for tests only (documented as such).

Token files must have a protected owner-only Windows DACL or private Unix mode.
"""
from __future__ import annotations

import os
import secrets
import stat
import tempfile


class TokenFileError(ValueError):
    """Raised for unusable token files (permissions, emptiness, missing file)."""


def generate_token(prefix: str = "gtw") -> str:
    """>= 32 chars of URL-safe entropy, prefixed for easy identification in logs."""
    return f"{prefix}_{secrets.token_urlsafe(24)}"


def read_token_file(path: str) -> str:
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            raise TokenFileError(f"token file {path} is not a regular file")
        with open(path, "r", encoding="utf-8") as f:
            _check_permissions(f.fileno(), path)
            value = f.read().strip()
    except OSError as e:
        raise TokenFileError(f"cannot open token file {path}: {e.strerror}") from e
    if not value:
        raise TokenFileError(f"token file {path} is empty")
    return value


def _check_permissions(fd: int, path: str) -> None:
    if os.name == "nt":
        from ._windows_acl import is_private

        if not is_private(fd):
            raise TokenFileError(f"token file {path} requires a protected owner-only Windows DACL")
    elif os.fstat(fd).st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise TokenFileError(f"token file {path} is group/other accessible; run chmod 600 first")


def write_token_file(path: str, token: str) -> None:
    """Publish a complete token only after verifying its permissions."""
    fd, temporary = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)))
    os.close(fd)
    try:
        if os.name == "nt":
            from ._windows_acl import protect

            protect(temporary)
        with open(temporary, "r+", encoding="utf-8") as f:
            _check_permissions(f.fileno(), temporary)
            f.write(token + "\n")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
