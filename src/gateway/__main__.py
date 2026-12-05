"""CLI: python -m gateway [--host] [--port] [--upstream mock|lab|worker|none] [--token|--token-file]"""
from __future__ import annotations

import argparse
import os
import signal
import sys
from pathlib import Path

from .config import Config
from .server import run
from .tokens import generate_token, read_token_file


def _configure_logging() -> None:
    """Send sanitized INFO logs to a file when GATEWAY_LOG_FILE is set.

    Evidence collection on Windows relies on this: without a handler Python
    drops INFO records, so the gateway log would be empty. The logger only ever
    receives request lines and lifecycle events (never bodies or credentials).
    """
    import logging
    import os
    path = os.environ.get("GATEWAY_LOG_FILE")
    if path:
        logging.basicConfig(filename=path, level=logging.INFO,
                            format="%(asctime)s %(levelname)s %(message)s", force=True)
    else:
        logging.basicConfig(level=logging.INFO,
                            format="%(asctime)s %(levelname)s %(message)s", force=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="gateway")
    ap.add_argument("--host", default=None)
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--upstream", choices=["mock", "lab", "worker", "none"], default=None)
    ap.add_argument("--token", default=None, help="test use only; prefer GATEWAY_TOKEN or --token-file")
    ap.add_argument("--token-file", default=None, help="private file containing the client token")
    ap.add_argument("--admin-token", default=None, help="enables /v1/gateway/* admin routes")
    ap.add_argument("--admin-token-file", default=None)
    ap.add_argument("--print-token", action="store_true", help="print ephemeral token (tests only)")
    args = ap.parse_args(argv)
    _configure_logging()

    cfg = Config.from_env() if "GATEWAY_TOKEN" in os.environ else Config()
    if args.host:
        cfg.host = args.host
    if args.port is not None:
        cfg.port = args.port
    if args.upstream:
        cfg.upstream = args.upstream
    if args.token:
        cfg.tokens = [args.token]
    elif args.token_file:
        cfg.tokens = [read_token_file(args.token_file)]
    if args.admin_token:
        cfg.admin_tokens = [args.admin_token]
    elif args.admin_token_file:
        cfg.admin_tokens = [read_token_file(args.admin_token_file)]
    if not cfg.tokens:
        cfg.tokens = [generate_token()]
        if not args.print_token:
            print("warning: no token supplied; generated an ephemeral one (use --print-token to see it)",
                  file=sys.stderr)
    cfg.validate()
    if args.print_token:
        print(f"GATEWAY_TOKEN={cfg.tokens[0]}", flush=True)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    control = os.environ.get("GATEWAY_INSTANCE_DIR")
    if control:
        directory = Path(control)
        run(cfg, quiet=True, stop_file=directory / "stop", ready_file=directory / "ready")
    else:
        run(cfg, quiet=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
