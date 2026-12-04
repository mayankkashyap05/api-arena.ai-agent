"""Group A/E: MCP fixture server — spec validation + real SDK client.

Two evidence levels are kept separate:
  * fixture JSON-RPC interop (group A, stdlib): the project's own client speaks
    the lifecycle to the fixture server over stdio.
  * SDK interop (group E): the official `mcp` python SDK as a client, skipped
    with a reason when the package is absent.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

from tests.groups import has_module

HAVE_MCP_SDK = has_module("mcp")
SERVER = os.path.join("src", "gateway", "mcp", "server.py")
ENV = {**os.environ, "PYTHONPATH": os.path.abspath("src")}


class FixtureJsonRpc(unittest.TestCase):
    """Stdlib JSON-RPC client against the fixture MCP server (newline-delimited stdio)."""

    def setUp(self):
        self.proc = subprocess.Popen([sys.executable, SERVER], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     text=True, env=ENV, cwd=os.getcwd())

    def tearDown(self):
        try:
            self.proc.kill()
        except OSError:
            pass
        self.proc.communicate(timeout=5)

    def rpc(self, obj):
        self.proc.stdin.write(json.dumps(obj) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        self.assertTrue(line, "server closed the stream unexpectedly")
        return json.loads(line)

    def init(self, version="2025-06-18"):
        r = self.rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                      "params": {"protocolVersion": version,
                                 "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}}})
        self.assertIn("result", r)
        return r["result"]

    def test_lifecycle(self):
        init = self.init()
        self.assertIn(init["protocolVersion"], {"2024-11-05", "2025-03-26", "2025-06-18"})
        self.assertEqual(init["serverInfo"]["name"], "phase3-fixture-mcp")
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        self.proc.stdin.flush()
        tools = self.rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]
        self.assertEqual(len(tools), 1)
        self.assertEqual(tools[0]["name"], "fixture_value")
        self.assertIn("inputSchema", tools[0], "tool descriptors must use inputSchema")
        call = self.rpc({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                         "params": {"name": "fixture_value", "arguments": {"key": "answer"}}})
        payload = json.loads(call["result"]["content"][0]["text"])
        self.assertEqual(payload, {"key": "answer", "value": 42})
        self.assertFalse(call["result"]["isError"])

    def test_negotiates_older_protocol_version(self):
        init = self.init("2024-11-05")
        self.assertEqual(init["protocolVersion"], "2024-11-05")

    def test_unknown_tool_is_an_rpc_error(self):
        self.init()
        r = self.rpc({"jsonrpc": "2.0", "id": 9, "method": "tools/call",
                      "params": {"name": "shell_exec", "arguments": {}}})
        self.assertIn("error", r)
        self.assertEqual(r["error"]["code"], -32602)

    def test_invalid_arguments_are_tool_errors_not_crashes(self):
        self.init()
        r = self.rpc({"jsonrpc": "2.0", "id": 10, "method": "tools/call",
                      "params": {"name": "fixture_value", "arguments": {"key": "nope"}}})
        self.assertTrue(r["result"]["isError"])

    def test_parse_error_handled(self):
        self.proc.stdin.write("this is not json\n")
        self.proc.stdin.flush()
        r = json.loads(self.proc.stdout.readline())
        self.assertEqual(r["error"]["code"], -32700)

    def test_unknown_method(self):
        self.init()
        r = self.rpc({"jsonrpc": "2.0", "id": 11, "method": "resources/list"})
        self.assertEqual(r["error"]["code"], -32601)

    def test_no_shell_tool_exposed(self):
        self.init()
        tools = self.rpc({"jsonrpc": "2.0", "id": 12, "method": "tools/list"})["result"]["tools"]
        names = {t["name"].lower() for t in tools}
        for banned in ("shell", "exec", "run", "write", "delete", "eval"):
            self.assertFalse(any(banned in n for n in names), f"tool {banned!r} must not exist")


@unittest.skipUnless(HAVE_MCP_SDK, "SKIP: official `mcp` python SDK not installed (pip install mcp)")
class OfficialMcpSdk(unittest.TestCase):
    """Real SDK client — separate evidence level from the stdlib fixture client."""

    def test_sdk_lifecycle(self):
        # Bound event-loop initialization as well as the protocol exchange.
        result = subprocess.run(
            [sys.executable, "-c",
             "from tests.phase4a.mcp_interop import OfficialMcpSdk; "
             "OfficialMcpSdk().exercise_sdk_lifecycle()"],
            capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def exercise_sdk_lifecycle(self):
        import asyncio
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        async def run():
            params = StdioServerParameters(command=sys.executable, args=[SERVER], env=ENV)
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    init = await session.initialize()
                    info = getattr(init, "server_info", None) or getattr(init, "serverInfo", None)
                    self.assertIsNotNone(info.name)
                    tools = await session.list_tools()
                    self.assertEqual(tools.tools[0].name, "fixture_value")
                    res = await session.call_tool("fixture_value", {"key": "zero"})
                    self.assertFalse(getattr(res, "isError", False))
                    return res

        res = asyncio.run(run())
        self.assertEqual(json.loads(res.content[0].text)["value"], 0)


class McpSeparation(unittest.TestCase):
    def test_mcp_server_is_not_imported_by_the_gateway_core(self):
        for root, _d, files in os.walk("src/gateway"):
            if "mcp" in root:
                continue
            for f in files:
                if f.endswith(".py"):
                    with open(os.path.join(root, f)) as fh:
                        src = fh.read()
                    self.assertNotIn("gateway.mcp", src,
                                     "the MCP fixture must stay separate from the gateway core")


if __name__ == "__main__":
    unittest.main()
