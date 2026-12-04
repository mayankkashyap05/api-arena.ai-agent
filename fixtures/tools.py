"""Fixture tool definitions used by the gateway and tests.

These are client-declared JSON Schemas. The gateway validates them and
forwards them upstream; it never executes them. Execution belongs to the
downstream client (Claude Code / a test client), which is the whole point.

fixture_read: read a deterministic fixture value by key.
  The *value* returned by a client is the client's business; the mock
  upstream only echoes what it receives.
fixture_double: double an integer (used to prove sequential dependency).
"""
ANTHROPIC_TOOLS = [
    {
        "name": "fixture_read",
        "description": "Read a named fixture value. Test fixture only.",
        "input_schema": {
            "type": "object",
            "properties": {
                "key": {"type": "string", "enum": ["alpha", "beta", "gamma"]},
                "nonce": {"type": "string"},
            },
            "required": ["key", "nonce"],
            "additionalProperties": False,
        },
    },
    {
        "name": "fixture_double",
        "description": "Double an integer. Test fixture only.",
        "input_schema": {
            "type": "object",
            "properties": {
                "input": {"type": "integer"},
                "nonce": {"type": "string"},
            },
            "required": ["input", "nonce"],
            "additionalProperties": False,
        },
    },
]

OPENAI_TOOLS = [
    {"type": "function", "function": {"name": t["name"], "description": t["description"],
                                      "parameters": t["input_schema"]}}
    for t in ANTHROPIC_TOOLS
]

FIXTURE_VALUES = {"alpha": 11, "beta": 31, "gamma": 7}
