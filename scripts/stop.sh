#!/usr/bin/env sh
# Stop a gateway started by start.sh (pid file mode) or any listener on the port.
set -eu
PORT="${GATEWAY_PORT:-8787}"
if command -v fuser >/dev/null 2>&1; then
  fuser -k -n tcp "$PORT" && echo "stopped listener on $PORT" || echo "no listener on $PORT"
else
  echo "fuser not available; stop the process manually" >&2; exit 1
fi
