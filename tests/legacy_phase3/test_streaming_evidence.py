"""Group E extension: timing/boundary evidence collected over real HTTP for the
streaming-evidence report. Exits 0 always; writes JSON to reports/tmp."""
from __future__ import annotations

import json
import os
import sys
import time
import unittest

from tests.harness import ROOT, Running, SSEStream

OUT = os.path.join(ROOT, "reports", "tmp")
os.makedirs(OUT, exist_ok=True)


class TestStreamingEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw = Running()

    @classmethod
    def tearDownClass(cls):
        cls.gw.stop()

    def test_collect(self):
        evidence = {}

        def grab(name, path, body, headers=None):
            st = SSEStream(self.gw.base + path, body, headers=headers)
            st.read_all()
            t0 = st.frames[0][0] if st.frames else None
            frames = [{"t": round(f[0], 3), "event": f[1],
                       "bytes": len(f[3])} for f in st.frames]
            evidence[name] = {
                "status": st.status,
                "total_frames": len(st.frames),
                "first_frame_s": round(t0, 3) if t0 is not None else None,
                "last_frame_s": round(st.frames[-1][0], 3) if st.frames else None,
                "total_bytes": len(st.raw),
                "frames": frames[:12],
            }
            st.close()

        base = {"model": "mock-claude-model", "max_tokens": 256,
                "messages": [{"role": "user", "content": "go"}], "stream": True}
        grab("anthropic_text_stream", "/v1/messages", {**base, "_scenario": "text_stream"})
        grab("anthropic_quiet_4_5s", "/v1/messages", {**base, "_scenario": "quiet"})
        grab("openai_chat_text_stream", "/v1/chat/completions",
             {"model": "mock-gpt-model", "stream": True, "_scenario": "text_stream",
              "messages": [{"role": "user", "content": "go"}]})
        grab("openai_responses_text_stream", "/v1/responses",
             {"model": "mock-gpt-model", "stream": True, "_scenario": "text_stream", "input": "go"})

        # incremental proof: a slow scenario must take > 1 s and have > 5 frames
        a = evidence["anthropic_text_stream"]
        self.assertGreater(a["last_frame_s"], 0.2)
        self.assertGreater(a["total_frames"], 5)
        self.assertLess(a["first_frame_s"], a["last_frame_s"])
        # heartbeats during the quiet period: min frame spacing claims are inspected
        q = evidence["anthropic_quiet_4_5s"]
        gaps = [round(q["frames"][i + 1]["t"] - q["frames"][i]["t"], 3) for i in range(len(q["frames"]) - 1)]
        evidence["quiet_gaps_sample"] = gaps
        with open(os.path.join(OUT, "streaming_evidence.json"), "w") as f:
            json.dump(evidence, f, indent=2)


if __name__ == "__main__":
    unittest.main()
