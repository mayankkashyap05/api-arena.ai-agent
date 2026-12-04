"""Gateway errors and per-protocol error envelopes.

Errors are explicit. The gateway never fabricates a successful response to
hide a failure, and never falls back to another provider.
"""
from __future__ import annotations

from typing import Optional


class GatewayError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status: int = 400,
        retryable: bool = False,
        error_class: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.retryable = retryable
        # Protocol-level type, e.g. "invalid_request_error" / "authentication_error"
        self.error_class = error_class or _class_for_status(status)


def _class_for_status(status: int) -> str:
    if status == 400:
        return "invalid_request_error"
    if status == 401:
        return "authentication_error"
    if status == 403:
        return "permission_error"
    if status == 404:
        return "not_found_error"
    if status == 409:
        return "invalid_request_error"
    if status == 413:
        return "request_too_large"
    if status == 422:
        return "invalid_request_error"
    if status == 429:
        return "rate_limit_error"
    if status == 503:
        return "api_error"
    return "api_error"


def anthropic_error_payload(err: GatewayError) -> dict:
    return {"type": "error", "error": {"type": err.error_class, "message": f"{err.code}: {err.message}"}}


def openai_error_payload(err: GatewayError) -> dict:
    return {
        "error": {
            "message": f"{err.code}: {err.message}",
            "type": err.error_class,
            "code": err.code,
            "param": None,
        }
    }


# Canonical gateway error constructors -------------------------------------
def auth_missing() -> GatewayError:
    return GatewayError("authentication_required", "missing credentials", 401, error_class="authentication_error")


def auth_invalid() -> GatewayError:
    return GatewayError("invalid_credentials", "credentials not accepted", 401, error_class="authentication_error")


def auth_conflict() -> GatewayError:
    return GatewayError(
        "conflicting_credentials",
        "Authorization and x-api-key present but differ",
        400,
        error_class="invalid_request_error",
    )


def bad_json() -> GatewayError:
    return GatewayError("invalid_json", "request body is not valid JSON", 400)


def body_too_large(limit: int) -> GatewayError:
    return GatewayError("request_too_large", f"body exceeds {limit} bytes", 413, error_class="request_too_large")


def unknown_route(path: str) -> GatewayError:
    return GatewayError("unknown_route", f"no route for {path}", 404, error_class="not_found_error")


def upstream_unavailable() -> GatewayError:
    return GatewayError(
        "upstream_unavailable",
        "no upstream adapter is configured; the gateway refuses to fall back to any provider",
        503,
        retryable=False,
        error_class="api_error",
    )
