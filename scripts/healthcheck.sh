#!/usr/bin/env sh
# Health-check the gateway with auth.
set -eu
BASE="${GATEWAY_BASE:-http://127.0.0.1:8787}"
TOKEN="${GATEWAY_TOKEN:?set GATEWAY_TOKEN}"
curl -fsS "$BASE/health" | python3 -m json.tool
curl -fsS -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"model":"mock-claude-model","max_tokens":16,"messages":[{"role":"user","content":"ping"}]}' \
  "$BASE/v1/messages" | python3 -c "import json,sys; d=json.load(sys.stdin); print('chat ok:', d['content'][0]['text'][:40])"
