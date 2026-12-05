"""Gateway configuration. Loopback-only binding is enforced (Phase 4A)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
VALID_UPSTREAMS = {"mock", "lab", "worker", "none"}


@dataclass
class Config:
    host: str = "127.0.0.1"
    port: int = 8787
    tokens: List[str] = field(default_factory=list)
    admin_tokens: List[str] = field(default_factory=list)   # admin routes disabled unless set
    max_body_bytes: int = 1024 * 1024
    max_tool_arg_bytes: int = 64 * 1024
    max_result_bytes: int = 1024 * 1024
    heartbeat_ms: int = 1500
    stream_max_seconds: float = 120.0
    queue_max: int = 64
    session_ttl_seconds: float = 3600.0
    turn_retention_seconds: float = 900.0
    max_sessions: int = 512
    max_concurrent: int = 64          # bounded thread/connection budget
    read_timeout_seconds: float = 30.0
    request_body_timeout_seconds: float = 15.0
    upstream: str = "mock"
    models: List[str] = field(default_factory=lambda: ["mock-claude-model", "lab-mock-claude"])

    def validate(self) -> None:
        if self.host not in LOOPBACK_HOSTS:
            raise ValueError(f"refusing to bind non-loopback host {self.host!r}; loopback-only binding is enforced")
        if self.upstream not in VALID_UPSTREAMS:
            raise ValueError(f"unknown upstream {self.upstream!r}; implemented: {sorted(VALID_UPSTREAMS)}")
        if not self.tokens:
            raise ValueError("at least one gateway token is required")

    @staticmethod
    def from_env() -> "Config":
        c = Config()
        c.host = os.environ.get("GATEWAY_HOST", c.host)
        c.port = int(os.environ.get("GATEWAY_PORT", str(c.port)))
        tok = os.environ.get("GATEWAY_TOKEN")
        if tok:
            c.tokens = [tok]
        admin = os.environ.get("GATEWAY_ADMIN_TOKEN")
        if admin:
            c.admin_tokens = [admin]
        c.upstream = os.environ.get("GATEWAY_UPSTREAM", c.upstream)
        c.validate()
        return c
