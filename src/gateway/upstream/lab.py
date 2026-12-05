"""claude-code-lab — a deterministic *test profile*, not a model.

Responds to ordinary Anthropic Messages requests (no custom fields, no custom
headers required). Scenarios are selected from what the *client* sent:

  1. Tool-result continuation: correlated with the ACTUAL tool calls in the
     transcript chain and the instruction that started it (CC-04/06/07/08/10/14
     flows); errored, partial and replayed results are represented accurately.
  2. Otherwise the scenario is selected by matching keywords in the latest
     user message (CC-01..CC-14). Only the client-declared tool registry is
     used; a tool the client did not supply is never invented (CC-11). Write
     and Edit are distinct classes, so registry ordering never changes what
     CC-05/CC-13 request.

Safety: the profile never reads files, never executes commands, never invents
arg names. It embeds a per-turn nonce so continuation tests must use the real
client-returned value.
"""
from __future__ import annotations

import json
import re
import threading
import time
from typing import Dict, Iterator, List, Optional

from ..events import (
    MockMarker, ResponseCancelled, ResponseCompleted, ResponseFailed,
    ResponseStarted, TextDelta, ToolArgumentDelta, ToolCallCompleted,
    ToolCallStarted, UsageUpdate,
)
from .base import ToolResultEnvelope, Upstream, UpstreamRequest

FILE_NONCE_ARG = "nonce"          # conventional arg name the lab asks clients to echo
BANNER = "claude-code-lab deterministic mock (not Claude, not Arena)"

# The disposable fixtures CC-14 reads. Used only to recognise the shape of an
# already-issued CC-14 chain when a continuation must be correlated with the
# actual tool calls (BUG-02), never to invent new requests.
MULTI_READ_PATHS = ("lab-multi-read-a.txt", "lab-multi-read-b.txt")


def _chunks(text: str, size: int = 8):
    for i in range(0, len(text), size):
        yield text[i:i + size]


def _classify_tool(tool: dict) -> str:
    """Classify a client-declared tool by name/schema, not by hard-coded names.

    BUG-01 fix: write/create and edit are *distinct* classes. Previously both
    mapped to "write", so a client registry that listed Edit before Write made
    CC-05 (native Write) request an Edit operation and CC-13 depend on
    registry ordering. Selection semantics must not depend on order.
    """
    name = (tool.get("name") or "").lower()
    schema = tool.get("input_schema") or {}
    props = schema.get("properties") or {}
    if "read" in name and ("file" in name or "path" in props or "file_path" in props):
        return "read"
    if any(k in name for k in ("write", "create", "edit")) and ("file_path" in props or "path" in props):
        return "edit" if "edit" in name else "write"
    if name in ("read", "read_file") or ("file_path" in props and schema.get("required") == ["file_path"]):
        return "read"
    if "fixture" in name:
        return "fixture"
    return "other"


class LabUpstream(Upstream):
    name = "claude-code-lab"

    def describe(self) -> dict:
        return {
            "adapter": "claude-code-lab",
            "is_mock": True,
            "is_real_model": False,
            "is_arena": False,
            "deterministic": True,
            "scenarios": ["CC-01", "CC-02", "CC-03", "CC-04", "CC-05", "CC-06",
                          "CC-07", "CC-08", "CC-09", "CC-10", "CC-11", "CC-12",
                          "CC-13", "CC-14"],
            "supports_reasoning": False,
            "supports_prompt_caching": False,
            "supports_thinking": False,
            "supports_server_tools": False,
        }

    # main ---------------------------------------------------------------
    def produce(self, req: UpstreamRequest) -> Iterator:
        ev = req.cancel_event
        yield MockMarker()
        yield ResponseStarted(model=req.model, message_id=f"msg_lab_{req.turn_id[-8:]}", turn_id=req.turn_id)

        tools = req.tools or []
        kinds = {t["name"]: _classify_tool(t) for t in tools}
        read_names = [n for n, k in kinds.items() if k == "read"]
        # BUG-01 fix: CC-05 requests only true write/create tools and CC-13
        # only true edit tools; a missing intended tool yields an explicit
        # unavailability message and is never substituted by the other.
        write_names = [n for n, k in kinds.items() if k == "write"]
        edit_names = [n for n, k in kinds.items() if k == "edit"]
        fixture_names = [n for n, k in kinds.items() if k == "fixture"]

        # ---- continuation: derive scenario from ACTUAL client results -------
        if req.tool_results:
            yield from self._continue(req, ev, tools, kinds)
            return

        # An existing chain without a current result is not a new instruction.
        # Delivery may have been lost, or the client may be replaying history.
        # New call IDs would not make repeating its side effects safe.
        if _chain_tool_uses(req.messages):
            yield TextDelta(f"[{BANNER}] existing tool chain without a current result; "
                            "delivery/completion is uncertain. No operation was reissued; "
                            "the client must resolve the pending operation or send a new instruction.")
            yield ResponseCompleted(stop_reason="end_turn")
            return

        text = _origin_user_text(req.messages)
        scenario = _pick_scenario(text)

        if scenario == "CC-02":
            for piece in _chunks(f"[{BANNER}] streaming test: one two three four five six seven eight.", 7):
                if ev.wait(0.01):
                    yield ResponseCancelled(); return
                yield TextDelta(piece)
            yield UsageUpdate(*_usage(req))
            yield ResponseCompleted(stop_reason="end_turn"); return

        if scenario == "CC-12":
            yield TextDelta(f"[{BANNER}] starting long mock stream; send cancellation to test CC-12.")
            for i in range(1, 41):
                if ev.wait(0.25):
                    yield ResponseCancelled(); return
                yield TextDelta(f" tick {i}")
            yield UsageUpdate(*_usage(req))
            yield ResponseCompleted(stop_reason="end_turn"); return

        if scenario == "CC-03":
            if not read_names:
                yield TextDelta(f"[{BANNER}] CC-11: no compatible file-reading tool was supplied by the client; "
                                "the lab does not invent one.")
                yield ResponseCompleted(stop_reason="end_turn"); return
            name = read_names[0]
            args = _build_read_args(tools, kinds, name, req.nonce)
            yield from self._emit_tool(req, ev, name, args, 0)
            yield UsageUpdate(*_usage(req))
            yield ResponseCompleted(stop_reason="tool_use"); return

        if scenario == "CC-05":
            if not write_names:
                yield TextDelta(f"[{BANNER}] CC-11: no file-writing tool was supplied; nothing requested.")
                yield ResponseCompleted(stop_reason="end_turn"); return
            name = write_names[0]
            args = _build_write_args(tools, name, req.nonce)
            yield from self._emit_tool(req, ev, name, args, 0)
            yield UsageUpdate(*_usage(req))
            yield ResponseCompleted(stop_reason="tool_use"); return

        if scenario == "CC-13":
            if not edit_names:
                yield TextDelta(f"[{BANNER}] CC-11: no compatible native Edit tool was supplied by the client.")
                yield ResponseCompleted(stop_reason="end_turn"); return
            name = edit_names[0]
            yield from self._emit_tool(req, ev, name, _build_edit_args(tools, name), 0)
            yield UsageUpdate(*_usage(req))
            yield ResponseCompleted(stop_reason="tool_use"); return

        if scenario == "CC-14":
            if not read_names:
                yield TextDelta(f"[{BANNER}] CC-11: a client-declared Read tool is required for CC-14.")
                yield ResponseCompleted(stop_reason="end_turn"); return
            for i in range(2):
                name = read_names[0]
                path = "lab-multi-read-a.txt" if i == 0 else "lab-multi-read-b.txt"
                yield from self._emit_tool(req, ev, name,
                                           _build_read_args(tools, kinds, name, req.nonce, path=path), i)
            yield UsageUpdate(*_usage(req))
            yield ResponseCompleted(stop_reason="tool_use"); return

        if scenario == "CC-07":
            picks = read_names[:1] + fixture_names[:1]
            if len(picks) < 2:
                yield TextDelta(f"[{BANNER}] CC-11: a read tool and a fixture tool are required for this scenario.")
                yield ResponseCompleted(stop_reason="end_turn"); return
            for i, name in enumerate(picks):
                if kinds.get(name) == "fixture":
                    args = _build_fixture_args(tools, name, "answer")
                else:
                    args = _build_read_args(tools, kinds, name, req.nonce)
                yield from self._emit_tool(req, ev, name, args, i)
            yield UsageUpdate(*_usage(req))
            yield ResponseCompleted(stop_reason="tool_use"); return

        if scenario == "CC-08":
            if not read_names:
                yield TextDelta(f"[{BANNER}] CC-11: no file-reading tool supplied; a sequential chain "
                                "needs a first read to depend on.")
                yield ResponseCompleted(stop_reason="end_turn"); return
            name = read_names[0]
            yield from self._emit_tool(req, ev, name, _build_read_args(tools, kinds, name, req.nonce), 0)
            yield UsageUpdate(*_usage(req))
            yield ResponseCompleted(stop_reason="tool_use"); return

        if scenario == "CC-09":
            if not fixture_names:
                yield TextDelta(f"[{BANNER}] CC-11: no project fixture MCP tool is present in the supplied registry "
                                f"({', '.join(sorted(kinds)) or 'none'}).")
                yield ResponseCompleted(stop_reason="end_turn"); return
            # BUG-03 fix: an ambiguous registry is resolvable when the client
            # names the intended fixture tool EXACTLY. Loose substring matching
            # is never used to select an MCP tool.
            name = _resolve_fixture_tool(text, fixture_names)
            if name is None:
                yield TextDelta(f"[{BANNER}] CC-09: several fixture tools are present "
                                f"({', '.join(sorted(fixture_names))}); the lab will not guess which "
                                "one you meant. Reply with the exact tool name of the single fixture "
                                "tool you intend; it must match one of the names above character for "
                                "character.")
                yield ResponseCompleted(stop_reason="end_turn"); return
            args = _build_fixture_args(tools, name, "answer")
            yield from self._emit_tool(req, ev, name, args, 0)
            yield UsageUpdate(*_usage(req))
            yield ResponseCompleted(stop_reason="tool_use"); return

        if scenario == "CC-10":
            if not fixture_names:
                yield TextDelta(f"[{BANNER}] CC-11: no project fixture tool is present in the supplied registry.")
                yield ResponseCompleted(stop_reason="end_turn"); return
            # BUG-03 fix: the former "echo" substring preference was loose
            # matching; with several fixture tools the client must name the
            # exact one, exactly as CC-09.
            name = _resolve_fixture_tool(text, fixture_names)
            if name is None:
                yield TextDelta(f"[{BANNER}] CC-10: several fixture tools are present "
                                f"({', '.join(sorted(fixture_names))}); name the exact fixture tool to invoke.")
                yield ResponseCompleted(stop_reason="end_turn"); return
            yield from self._emit_tool(req, ev, name, _build_fixture_args(tools, name, "answer"), 0)
            yield UsageUpdate(*_usage(req))
            yield ResponseCompleted(stop_reason="tool_use"); return

        # CC-01 default: plain identified text
        yield TextDelta(f"[{BANNER}] CC-01 plain text response. Tools supplied: "
                        f"{', '.join(sorted(kinds)) or 'none'}.")
        yield UsageUpdate(*_usage(req))
        yield ResponseCompleted(stop_reason="end_turn")

    # continuation --------------------------------------------------------
    def _continue(self, req: UpstreamRequest, ev: threading.Event, tools: List[dict], kinds: Dict[str, str]) -> Iterator:
        results = req.tool_results
        last = results[-1]
        payload = last.result if isinstance(last.result, dict) else {"raw": str(last.result)}

        # BUG-02 fix: a continuation is associated with the ACTUAL tool calls
        # the client answered. The scenario is recovered from the latest user
        # *text* message (a tool-result-only message carries no instruction,
        # which is what made the old text probe return "" and fall through to
        # the wrong branch), and every aggregation below is keyed by the call
        # ids present in the transcript chain — never by arbitrary history.
        chain = _chain_tool_uses(req.messages)
        chain_ids = [call_id for call_id, _, _ in chain]
        chain_args = {call_id: args for call_id, _, args in chain}
        origin_scenario = _origin_scenario(req.messages)
        accepted = [r for r in req.history_tool_results if not r.is_error]
        accepted_by_id = {r.call_id: r for r in accepted}
        pending = [cid for cid in chain_ids if cid not in accepted_by_id]
        chain_set = set(chain_ids)

        # 1) A denied/failed/blocked result is reported explicitly against its
        #    call id: never retried, never presented as success, even when
        #    sibling results in the same batch were accepted.
        errored = [r for r in results if r.is_error]
        if errored:
            failed = ", ".join(f"{r.call_id} ({r.name})" for r in errored)
            siblings = ", ".join(r.call_id for r in results if not r.is_error)
            extra = f" Sibling results accepted in the same batch: {siblings}." if siblings else ""
            yield TextDelta(f"[{BANNER}] CC-06: the client reported a failed/denied tool result for "
                            f"{failed}; the lab does not retry automatically and does not treat the "
                            f"operation as completed.{extra}")
            yield UsageUpdate(*_usage(req)); yield ResponseCompleted(stop_reason="end_turn"); return

        # 2) Fully answered chain: aggregate per call id.
        if chain_ids and not pending:
            chain_kinds = [_kind_of_name(name, kinds) for _, name, _ in chain]
            paths = {str(chain_args[cid].get("file_path") or chain_args[cid].get("path") or "")
                     for cid, _, _ in chain}
            multi_read = (len(chain) >= 2 and all(k == "read" for k in chain_kinds)
                          and set(MULTI_READ_PATHS) <= paths)
            if origin_scenario == "CC-14" or multi_read:
                shown = [{"call_id": cid, "tool": name,
                          "result": accepted_by_id[cid].result} for cid, name, _ in chain]
                yield TextDelta(f"[{BANNER}] CC-14 independent Read continuation: every issued Read "
                                f"was answered by the client; accepted values by call id: "
                                f"{json.dumps(shown, ensure_ascii=False)[:900]}.")
                yield UsageUpdate(*_usage(req)); yield ResponseCompleted(stop_reason="end_turn"); return
            if origin_scenario == "CC-08":
                chain_results = _completed_read_chain(req.messages, req.history_tool_results)
                if len(chain_results) >= 2:
                    shown08 = [{"call_id": r.call_id, "result": r.result} for r in chain_results]
                    yield TextDelta(f"[{BANNER}] CC-08 sequential continuation: client returned "
                                    f"{json.dumps(shown08, ensure_ascii=False)[:800]}.")
                    yield UsageUpdate(*_usage(req)); yield ResponseCompleted(stop_reason="end_turn"); return
            if len(chain) > 1:
                shown = [{"call_id": r.call_id, "tool": r.name, "result": r.result,
                          "is_error": r.is_error}
                         for r in req.history_tool_results if r.call_id in chain_set]
                blob = json.dumps(shown, ensure_ascii=False)[:900]
                if origin_scenario == "CC-07":
                    yield TextDelta(f"[{BANNER}] CC-07: the client returned {blob}.")
                else:
                    yield TextDelta(f"[{BANNER}] multi-tool continuation: the client returned {blob}.")
                yield UsageUpdate(*_usage(req)); yield ResponseCompleted(stop_reason="end_turn"); return

        # 3) Partial completion is represented accurately: report what was
        #    accepted, name what is still pending, fabricate nothing and do not
        #    re-issue calls automatically. (CC-08's first-result hop is handled
        #    below and is a designed chain step, not a partial state.)
        if chain_ids and pending and origin_scenario != "CC-08" and any(r.call_id in chain_set for r in results):
            got = ", ".join(f"{r.call_id}={json.dumps(r.result, ensure_ascii=False)[:160]}"
                            for r in results if r.call_id in chain_set)
            yield TextDelta(f"[{BANNER}] partial completion: accepted result(s) {got}; call id(s) "
                            f"{', '.join(pending)} have no accepted result yet. The lab will not "
                            f"fabricate missing values and will not re-issue calls automatically.")
            yield UsageUpdate(*_usage(req)); yield ResponseCompleted(stop_reason="end_turn"); return

        # 4) Defensive synthetic path: several results but no transcript chain
        #    to key on. Aggregate everything with call ids; claim no scenario
        #    beyond what the client actually returned.
        if len(results) > 1 and not chain_ids:
            shown = [{"call_id": r.call_id, "tool": r.name, "result": r.result,
                      "is_error": r.is_error} for r in results]
            yield TextDelta(f"[{BANNER}] multi-result continuation: the client returned "
                            f"{json.dumps(shown, ensure_ascii=False)[:900]}.")
            yield UsageUpdate(*_usage(req)); yield ResponseCompleted(stop_reason="end_turn"); return

        last_kind = kinds.get(last.name or "", "") or _kind_of_name(last.name or "", {})
        if last_kind == "read" and len(results) == 1 and _beginning_of_read_chain(req.messages):
            value = payload.get("value")
            if not isinstance(value, str) or value not in ("answer", "zero"):
                match = re.search(r"\bNEXT_FIXTURE=(answer|zero)\b", str(payload.get("content", "")))
                value = match[1] if match else None
            if value:
                # The second fixture is selected ONLY from the accepted first
                # result and ONLY from the closed {answer, zero} set, so the
                # derived path is always inside the dedicated fixture set
                # (lab-fixture-answer.txt / lab-fixture-zero.txt). Traversal,
                # oversized or missing selectors can never shape a path.
                args = _build_read_args(tools, kinds, last.name, req.nonce,
                                        path=f"lab-fixture-{value}.txt")
                yield from self._emit_tool(req, ev, last.name, args, 0)
                yield UsageUpdate(*_usage(req)); yield ResponseCompleted(stop_reason="tool_use"); return
            yield TextDelta(f"[{BANNER}] CC-08 chain halted: the accepted first result for "
                            f"{last.call_id} carried no valid dependency selector (allowed: "
                            f"answer|zero, exact match only); no second Read was issued and no "
                            f"path outside the dedicated fixture set can be derived.")
            yield UsageUpdate(*_usage(req)); yield ResponseCompleted(stop_reason="end_turn"); return

        if last_kind == "fixture":
            yield TextDelta(f"[{BANNER}] CC-10: fixture tool {last.name} completed through the ordinary "
                            f"tool lifecycle; client returned {json.dumps(payload, ensure_ascii=False)[:300]}.")
            yield UsageUpdate(*_usage(req)); yield ResponseCompleted(stop_reason="end_turn"); return

        # echo whatever the CLIENT actually returned (CC-04)
        shown = {k: payload.get(k) for k in ("value", "nonce", "content", "error", "path", "file_path") if k in payload}
        if not shown:
            shown = payload
        yield TextDelta(f"[{BANNER}] CC-04 continuation: client returned {json.dumps(shown, ensure_ascii=False)[:400]} "
                        f"for call {last.call_id}.")
        yield UsageUpdate(*_usage(req)); yield ResponseCompleted(stop_reason="end_turn")

    # tool emission -------------------------------------------------------
    def _emit_tool(self, req: UpstreamRequest, ev: threading.Event, name: str, args: dict, index: int,
                   invalid: bool = False) -> Iterator:
        call_id = f"call_lab_{req.nonce}_{index}"
        yield ToolCallStarted(index=index, call_id=call_id, name=name)
        payload = json.dumps(args, ensure_ascii=False)
        for piece in _chunks(payload, 9):
            if ev.is_set():
                yield ResponseCancelled(); return
            time.sleep(0.002)
            yield ToolArgumentDelta(call_id=call_id, partial_json=piece)
        yield ToolCallCompleted(call_id=call_id, name=name, arguments=args, invalid=invalid)


def _last_user_text(messages: list) -> str:
    for m in reversed(messages or []):
        if m.get("role") != "user":
            continue
        c = m.get("content")
        if isinstance(c, str):
            return c
        if isinstance(c, list):
            return " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
    return ""


def _origin_user_text(messages: list) -> str:
    """The instruction text that started the current tool chain.

    BUG-02: a tool-result-only user message carries no instruction; the old
    probe treated it as the scenario source and returned "". This scans past
    result-only messages (and empty ones) to the latest user message that
    actually carries text — Anthropic full-history continuations included.
    """
    for m in reversed(messages or []):
        if m.get("role") != "user":
            continue
        c = m.get("content")
        if isinstance(c, str):
            if c.strip():
                return c
            continue
        if isinstance(c, list):
            if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
                continue          # part of the chain, not an instruction
            text = " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
            if text.strip():
                return text
    return ""


def _origin_scenario(messages: list) -> str:
    text = _origin_user_text(messages)
    return _pick_scenario(text) if text else ""


def _chain_tool_uses(messages: list) -> list:
    """(call_id, name, arguments) of the assistant tool calls the client is
    answering: the tool_use / tool_calls blocks emitted after the latest user
    *text* message. Handles both the Anthropic block shape and the OpenAI
    `tool_calls` shape. Correlating continuations with these actual calls is
    the BUG-02 fix; older chains before the origin are excluded."""
    messages = messages or []
    start = -1
    for i in range(len(messages) - 1, -1, -1):
        m = messages[i]
        if m.get("role") != "user":
            continue
        c = m.get("content")
        if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
            continue
        text = c if isinstance(c, str) else (
            " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
            if isinstance(c, list) else "")
        if text.strip():
            start = i
            break
    calls = []
    for m in messages[start + 1:]:
        if m.get("role") != "assistant":
            continue
        content = m.get("content")
        if isinstance(content, list):
            for b in content:
                if isinstance(b, dict) and b.get("type") == "tool_use" and isinstance(b.get("id"), str):
                    args = b.get("input")
                    calls.append((b["id"], str(b.get("name", "")), args if isinstance(args, dict) else {}))
        for tc in m.get("tool_calls") or []:
            if not isinstance(tc, dict) or not isinstance(tc.get("id"), str):
                continue
            fn = tc.get("function") or {}
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except (TypeError, ValueError):
                args = {}
            calls.append((tc["id"], str(fn.get("name", "")), args if isinstance(args, dict) else {}))
    return calls


def _resolve_fixture_tool(text: str, fixture_names: List[str]) -> Optional[str]:
    """Resolve an explicitly named fixture MCP tool (BUG-03 fix).

    Exact, case-sensitive, token-boundary matching only: a name embedded in a
    longer identifier never counts, and naming a non-fixture tool is not a
    fixture selection. A single fixture tool needs no disambiguation; several
    require exactly one exact name in the instruction, otherwise the result is
    None (refuse) — the lab never guesses and never substring-matches.
    """
    if len(fixture_names) == 1:
        return fixture_names[0]
    found = None
    for name in sorted(fixture_names):
        pattern = r"(?<![A-Za-z0-9_-])" + re.escape(name) + r"(?![A-Za-z0-9_-])"
        if re.search(pattern, text or ""):
            if found is not None:
                return None            # two different fixture names: still ambiguous
            found = name
    return found


def _kind_of_name(name: str, kinds: Dict[str, str]) -> str:
    """Registry class for a tool name, with a name-only fallback for
    transcripts whose registry is unavailable. Used only to describe calls the
    client already issued; it never selects a tool to request."""
    kind = kinds.get(name or "")
    if kind and kind != "other":
        return kind
    n = (name or "").lower()
    if "fixture" in n:
        return "fixture"
    if "read" in n:
        return "read"
    if "edit" in n:
        return "edit"
    if "write" in n or "create" in n:
        return "write"
    return kind or "other"


def _pick_scenario(text: str) -> str:
    """Deterministic keyword dispatch; explicit `cc-NN` always wins.

    Only the latest user message is inspected, and only keywords — never
    gateway-specific headers or body fields (review item 4A-A).
    """
    t = (text or "").lower()
    for n in range(1, 15):
        if f"cc-{n:02d}" in t:
            return f"CC-{n:02d}"
    if "cancel" in t:
        return "CC-12"
    if "sequential" in t or "then read" in t or "chain" in t:
        return "CC-08"
    if "stream" in t:
        return "CC-02"
    if ("write" in t or "create" in t) and "file" in t:
        return "CC-05"
    if "two tools" in t or "two independent" in t or "both fixtures" in t:
        return "CC-07"
    # file verbs win over the generic "fixture" keyword: a prompt like
    # "read lab-fixture.txt" is a native-Read test, not an MCP test.
    if "read" in t and ("file" in t or ".txt" in t):
        return "CC-03"
    if "mcp" in t or "fixture" in t:
        return "CC-09"
    return "CC-01"


def _beginning_of_read_chain(messages: list) -> bool:
    calls = 0
    for message in reversed(messages):
        content = message.get("content")
        blocks = [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []
        if message.get("role") == "assistant":
            calls += sum(block.get("type") == "tool_use" for block in blocks)
        elif message.get("role") == "user" and not any(block.get("type") == "tool_result" for block in blocks):
            return calls == 1 and _pick_scenario(_last_user_text([message])) == "CC-08"
    return False


def _completed_read_chain(messages: list, history_results: list) -> list:
    """Return accepted Read results belonging to the latest CC-08 user turn.

    The client may send the complete conversation history on every Messages
    request. Restrict aggregation to call ids emitted after the latest user
    text turn so results from older chains cannot leak into the final answer.
    """
    start = None
    for i in range(len(messages) - 1, -1, -1):
        message = messages[i]
        if message.get("role") != "user":
            continue
        blocks = message.get("content") if isinstance(message.get("content"), list) else []
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in blocks):
            continue
        text = _last_user_text([message])
        if text:
            start = i
            if _pick_scenario(text) != "CC-08":
                return []
            break
    if start is None:
        return []

    read_call_ids = []
    for message in messages[start + 1:]:
        if message.get("role") != "assistant" or not isinstance(message.get("content"), list):
            continue
        for block in message["content"]:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            name = str(block.get("name", "")).lower()
            if "read" in name and isinstance(block.get("id"), str):
                read_call_ids.append(block["id"])

    by_id = {r.call_id: r for r in history_results if not r.is_error}
    ordered = [by_id[cid] for cid in read_call_ids if cid in by_id]
    return ordered


def _build_read_args(tools: List[dict], kinds: Dict[str, str], name: str, nonce: str,
                     path: str = "lab-fixture.txt") -> dict:
    schema = next(t for t in tools if t["name"] == name)["input_schema"]
    props = schema.get("properties") or {}
    required = schema.get("required") or []
    args = {}
    if "file_path" in props:
        args["file_path"] = path
    if "path" in props:
        args["path"] = path
    if "nonce" in props:
        args["nonce"] = nonce
    return {k: v for k, v in args.items() if k in required or k in props}


def _build_write_args(tools: List[dict], name: str, nonce: str) -> dict:
    schema = next(t for t in tools if t["name"] == name)["input_schema"]
    props = schema.get("properties") or {}
    args = {}
    if "file_path" in props:
        args["file_path"] = "lab-disposable-write.txt"
    if "path" in props:
        args["path"] = "lab-disposable-write.txt"
    content = f"created by claude-code-lab mock; nonce={nonce}\n"
    if "content" in props:
        args["content"] = content
    edit = {"old_string": "", "new_string": content}
    if edit.keys() <= props.keys():
        args.update(edit)
    edits = props.get("edits")
    items = edits.get("items") if isinstance(edits, dict) else None
    if isinstance(items, dict) and edit.keys() <= (items.get("properties") or {}).keys():
        args["edits"] = [edit]
    if "nonce" in props:
        args["nonce"] = nonce
    return args


def _build_edit_args(tools: List[dict], name: str) -> dict:
    """Build only the known harmless replacement using the client's schema."""
    schema = next(t for t in tools if t["name"] == name)["input_schema"]
    props = schema.get("properties") or {}
    candidates = {
        "file_path": "lab-edit-fixture.txt", "path": "lab-edit-fixture.txt",
        "old_string": "EDIT_BEFORE", "old_text": "EDIT_BEFORE", "oldText": "EDIT_BEFORE",
        "new_string": "EDIT_AFTER", "new_text": "EDIT_AFTER", "newText": "EDIT_AFTER",
        "replace_all": False,
    }
    args = {key: value for key, value in candidates.items() if key in props}
    nested = props.get("edits", {}).get("items", {}).get("properties", {})
    if {"old_string", "new_string"} <= nested.keys():
        args["edits"] = [{"old_string": "EDIT_BEFORE", "new_string": "EDIT_AFTER"}]
    return args


def _build_fixture_args(tools: List[dict], name: str, key: str) -> dict:
    schema = next(t for t in tools if t["name"] == name)["input_schema"]
    props = schema.get("properties") or {}
    args = {}
    if "key" in props:
        args["key"] = key
    if "value" in props:
        args["value"] = "lab-echo"
    return args


def _usage(req: UpstreamRequest) -> tuple:
    chars = len(json.dumps(req.messages)) + len(req.system or "")
    return (max(1, chars // 4), 16)
