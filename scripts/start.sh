#!/usr/bin/env sh
# Start the gateway in the background (loopback only).
set -eu
cd "$(dirname "$0")/.."
PYTHONPATH=src exec python3 -m gateway --host 127.0.0.1 --port "${GATEWAY_PORT:-8787}" "$@"
