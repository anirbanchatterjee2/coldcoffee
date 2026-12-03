"""MCP server protocol tests: initialize, discovery, tools, framing."""

import io
import json
from pathlib import Path

from agent_minimiser.agent_api import AgentAPI
from agent_minimiser.mcp_server import TOOLS, handle_message, serve

ROOT = Path(__file__).resolve().parent.parent
BROKEN = json.loads((ROOT / "examples" / "pipeline_broken.json").read_text(encoding="utf-8"))

TINY_APP = {
    "name": "tiny",
    "inputs": [{"name": "a", "type": "float"}, {"name": "b", "type": "float"}],
    "nodes": [{"id": "n", "op": "add", "args": {"a": {"input": "a"}, "b": {"input": "b"}}}],
    "outputs": {"sum": {"ref": "n"}},
}


def _call(api, name, arguments):
    return handle_message(api, {
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    })


def _payload(response):
    return json.loads(response["result"]["content"][0]["text"])


def test_initialize_echoes_supported_protocol():
    resp = handle_message(AgentAPI(), {
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "t"}},
    })
    assert resp["result"]["protocolVersion"] == "2025-03-26"
    assert resp["result"]["serverInfo"]["name"] == "coldcoffee"
    assert "instructions" in resp["result"]


def test_notifications_return_none():
    assert handle_message(AgentAPI(), {"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_tools_list_has_core_surface():
    resp = handle_message(AgentAPI(), {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    names = {t["name"] for t in resp["result"]["tools"]}
    assert {"list_primitives", "create_app", "validate", "execute",
            "diagnose", "patch_app", "register_component"} <= names
    assert all("inputSchema" in t for t in resp["result"]["tools"])
    assert names == {t["name"] for t in TOOLS}


def test_list_primitives_via_mcp():
    api = AgentAPI()
    payload = _payload(_call(api, "list_primitives", {}))
    assert isinstance(payload, list) and len(payload) > 60
    assert any(p["name"] == "filter_list" for p in payload)


def test_create_and_execute_via_mcp():
    api = AgentAPI()
    created = _payload(_call(api, "create_app", TINY_APP))
    assert created["valid"]
    executed = _payload(_call(api, "execute", {"app": "tiny", "inputs": {"a": 2, "b": 3}}))
    assert executed["ok"] and executed["outputs"]["sum"] == 5
    assert executed["explains"].startswith("## Execution")


def test_validation_failure_is_structured_not_iserror():
    api = AgentAPI()
    api.load_app(BROKEN)
    resp = _call(api, "validate", {"app": "purchase_pipeline"})
    assert "isError" not in resp["result"]
    payload = _payload(resp)
    assert payload["valid"] is False
    assert any(e["node"] == "n_enriched" for e in payload["errors"])


def test_diagnose_via_mcp():
    api = AgentAPI()
    api.load_app(BROKEN)
    executed = _payload(_call(api, "execute", {"app": "purchase_pipeline", "inputs": {}}))
    diag = _payload(_call(api, "diagnose", {"execution": executed}))
    assert diag["action"] == "create_app"
    assert diag["hint"]


def test_unknown_tool_is_error():
    resp = _call(AgentAPI(), "does_not_exist", {})
    assert resp["result"]["isError"] is True


def test_missing_target_is_error():
    resp = _call(AgentAPI(), "execute", {"inputs": {}})
    assert resp["result"]["isError"] is True
    assert "program" in resp["result"]["content"][0]["text"]


def test_serve_newline_framing():
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    ]
    inp = io.BytesIO(b"\n".join(json.dumps(m).encode() for m in msgs) + b"\n")
    out = io.BytesIO()
    serve(stdin=inp, stdout=out, api=AgentAPI())
    lines = [json.loads(l) for l in out.getvalue().splitlines()]
    assert [l["id"] for l in lines] == [1, 2]
    assert lines[1]["result"]["tools"]


def test_serve_content_length_framing():
    body = json.dumps({"jsonrpc": "2.0", "id": 7, "method": "ping"}).encode()
    inp = io.BytesIO(b"Content-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
    out = io.BytesIO()
    serve(stdin=inp, stdout=out, api=AgentAPI())
    line = json.loads(out.getvalue().splitlines()[0])
    assert line["id"] == 7 and line["result"] == {}
