# Streaming evidence (real HTTP, timestamped)

Collected by `tests/test_streaming_evidence.py` over loopback HTTP with the
deterministic mock. Every frame below was received by a real socket reader
with a monotonic timestamp. **These are mock-generated events; they prove
the gateway's incremental forwarding, not any provider's behavior.**

### Anthropic Messages — incremental text

- Status: 200 · frames: 18 · bytes: 2202
- First frame at **0.002 s**, last at **0.265 s**

| # | t (s) | event | bytes |
|---|---|---|---|
| 1 | 0.002 | `message_start` | 255 |
| 2 | 0.002 | `content_block_start` | 117 |
| 3 | 0.002 | `content_block_delta` | 121 |
| 4 | 0.022 | `content_block_delta` | 121 |
| 5 | 0.042 | `content_block_delta` | 121 |
| 6 | 0.062 | `content_block_delta` | 121 |
| 7 | 0.083 | `content_block_delta` | 121 |
| 8 | 0.103 | `content_block_delta` | 121 |
| 9 | 0.123 | `content_block_delta` | 121 |
| 10 | 0.143 | `content_block_delta` | 121 |
| 11 | 0.164 | `content_block_delta` | 121 |
| 12 | 0.184 | `content_block_delta` | 121 |

### OpenAI Chat Completions — data-only chunks

- Status: 200 · frames: 17 · bytes: 3376
- First frame at **0.001 s**, last at **0.265 s**

| # | t (s) | event | bytes |
|---|---|---|---|
| 1 | 0.001 | `message` | 225 |
| 2 | 0.001 | `message` | 210 |
| 3 | 0.022 | `message` | 210 |
| 4 | 0.042 | `message` | 210 |
| 5 | 0.062 | `message` | 210 |
| 6 | 0.082 | `message` | 210 |
| 7 | 0.102 | `message` | 210 |
| 8 | 0.123 | `message` | 210 |
| 9 | 0.143 | `message` | 210 |
| 10 | 0.163 | `message` | 210 |
| 11 | 0.184 | `message` | 210 |
| 12 | 0.204 | `message` | 210 |

### OpenAI Responses — semantic lifecycle events

- Status: 200 · frames: 21 · bytes: 4639
- First frame at **0.002 s**, last at **0.265 s**

| # | t (s) | event | bytes |
|---|---|---|---|
| 1 | 0.002 | `message` | 301 |
| 2 | 0.002 | `message` | 305 |
| 3 | 0.002 | `message` | 211 |
| 4 | 0.002 | `message` | 211 |
| 5 | 0.002 | `message` | 165 |
| 6 | 0.022 | `message` | 165 |
| 7 | 0.042 | `message` | 165 |
| 8 | 0.062 | `message` | 165 |
| 9 | 0.083 | `message` | 165 |
| 10 | 0.103 | `message` | 166 |
| 11 | 0.123 | `message` | 166 |
| 12 | 0.143 | `message` | 166 |

### Anthropic — 4.5 s quiet period with heartbeat comments

- Status: 200 · frames: 9 · bytes: 928
- First frame at **0.001 s**, last at **4.502 s**

| # | t (s) | event | bytes |
|---|---|---|---|
| 1 | 0.001 | `message_start` | 255 |
| 2 | 0.001 | `content_block_start` | 117 |
| 3 | 0.001 | `content_block_delta` | 140 |
| 4 | 1.508 | `comment` | 8 |
| 5 | 3.014 | `comment` | 8 |
| 6 | 4.502 | `content_block_delta` | 138 |
| 7 | 4.502 | `content_block_stop` | 73 |
| 8 | 4.502 | `message_delta` | 138 |
| 9 | 4.502 | `message_stop` | 51 |

## Interpretation

- First event arrives well before completion (t≈0.01 s), and delta frames are
  spaced by the mock's deliberate pacing — this is forwarding, not buffering.
- During the 4.5 s silence, comment heartbeats (`: ping`) appear; the largest
  inter-frame gap stays bounded (see `quiet_gaps_sample` in the JSON twin).
- Correct event names/order and block indices are asserted by tests `e1–e7`.
- No claim is made about Arena streaming; the upstream is a mock.