"""MCP (Model Context Protocol) server for Coldcoffee / Agent Minimiser.

Exposes the execution VM to any MCP client over stdio — Claude Code,
Cursor, OpenCode, or a custom agent — so no Python SDK is required.
The agent discovers the typed primitive catalogue, submits a graph,
gets pre-run validation with repair hints, and executes deterministically.

Run:
    python -m agent_minimiser.mcp_server
    # or the installed entry point:
    am-mcp

Transport: JSON-RPC 2.0 over stdio. Accepts both newline-delimited JSON
(the MCP stdio standard) and Content-Length framed messages.

Design note: validation and runtime failures are *structured tool
results* (``ok: false`` with node + hint), not MCP ``isError`` responses.
``isError`` is reserved for protocol/tool-usage failures, so agents can
branch on domain outcomes without treating them as transport errors.
"""

from __future__ import annotations

import io
import json
import sys

from . import __version__
from .agent_api import AgentAPI

SERVER_NAME = "coldcoffee"
PROTOCOL_VERSION = "2025-06-18"
SUPPORTED_PROTOCOLS = {"2024-11-05", "2025-03-26", "2025-06-18"}

INSTRUCTIONS = """\
Coldcoffee is a deterministic, statically validated execution VM for
agent-authored workflows. Build applications as IR graphs of typed
primitives — do not generate source code.

Workflow:
1. list_primitives -> discover verified ops and their signatures.
2. create_app (or register_component) -> submit inputs/nodes/outputs.
3. If validation fails, read each error's {node, message, hint} and fix
   the graph with patch_app. Validation runs before any execution.
4. execute -> get outputs, a per-node trace, events, state, and a
   human-readable `explains` narrative.

Nodes reference values with {"input": name}, {"ref": prior_node_id}, or
{"const": value}. Use op "call" with params.component to invoke a
registered subgraph as one node. Version the program as "0.2".
"""


class _ToolError(Exception):
    """Tool-usage error (reported as MCP isError)."""


def _obj(props: dict, required: list[str] | None = None) -> dict:
    schema = {"type": "object", "properties": props}
    if required:
        schema["required"] = required
    return schema


_ARG = {"type": "object", "description": "Arg: {input: name} | {ref: node_id} | {const: value}"}
_NODES = {"type": "array", "items": {"type": "object"}, "description": "IR nodes"}
_INPUTS = {"type": "array", "items": {"type": "object"}, "description": "Input declarations"}
_OUTPUTS = {"type": "object", "description": "Output name -> Arg"}
_PROGRAM = {"type": "object", "description": "Full IR program (version 0.2)"}

TOOLS: list[dict] = [
    {
        "name": "list_primitives",
        "description": "List every verified primitive with its typed signature, category, and description. Call this first.",
        "inputSchema": _obj({}),
    },
    {
        "name": "describe",
        "description": "Platform version, IR version, primitive count, and registered apps/components.",
        "inputSchema": _obj({}),
    },
    {
        "name": "create_app",
        "description": "Create or replace an application from structured parts. Returns static validation errors with repair hints.",
        "inputSchema": _obj({
            "name": {"type": "string"},
            "inputs": _INPUTS,
            "nodes": _NODES,
            "outputs": _OUTPUTS,
            "description": {"type": "string"},
            "components": {"type": "object", "description": "Optional name -> subgraph map"},
        }, ["name", "nodes", "outputs"]),
    },
    {
        "name": "validate",
        "description": "Statically validate an IR program (or a registered app by name) without executing it.",
        "inputSchema": _obj({"program": _PROGRAM, "app": {"type": "string"}}),
    },
    {
        "name": "execute",
        "description": "Validate then execute an IR program (or registered app) with inputs. Returns outputs, trace, events, state, explains, and graph.",
        "inputSchema": _obj({
            "program": _PROGRAM,
            "app": {"type": "string"},
            "inputs": {"type": "object"},
            "state": {"type": "object"},
        }),
    },
    {
        "name": "explain",
        "description": "Execute and return only the human-readable markdown narrative of what happened.",
        "inputSchema": _obj({
            "program": _PROGRAM,
            "app": {"type": "string"},
            "inputs": {"type": "object"},
            "state": {"type": "object"},
        }),
    },
    {
        "name": "diagnose",
        "description": "Extract the repair action {node, message, hint, action} from a failed execution result.",
        "inputSchema": _obj({"execution": {"type": "object"}}, ["execution"]),
    },
    {
        "name": "patch_app",
        "description": "Merge structured changes into one node of a registered app (the repair unit), then re-validate.",
        "inputSchema": _obj({
            "name": {"type": "string"},
            "node_id": {"type": "string"},
            "changes": {"type": "object"},
        }, ["name", "node_id", "changes"]),
    },
    {
        "name": "register_component",
        "description": "Validate a subgraph and register it for reuse via op 'call'. Compile once, invoke anywhere.",
        "inputSchema": _obj({
            "name": {"type": "string"},
            "inputs": _INPUTS,
            "nodes": _NODES,
            "outputs": _OUTPUTS,
            "description": {"type": "string"},
        }, ["name", "nodes", "outputs"]),
    },
    {
        "name": "register_app_as_component",
        "description": "Promote an existing validated app into a reusable component.",
        "inputSchema": _obj({
            "app": {"type": "string"},
            "component_name": {"type": "string"},
        }, ["app"]),
    },
    {
        "name": "list_apps",
        "description": "List registered application names.",
        "inputSchema": _obj({}),
    },
    {
        "name": "list_components",
        "description": "List registered component names.",
        "inputSchema": _obj({}),
    },
    {
        "name": "get_app",
        "description": "Return a registered app's IR program.",
        "inputSchema": _obj({"name": {"type": "string"}}, ["name"]),
    },
]

_TOOL_NAMES = {t["name"] for t in TOOLS}


def _target(api: AgentAPI, args: dict):
    """Resolve an app name or inline program from tool arguments."""
    if args.get("program") is not None:
        return args["program"]
    if args.get("app") is not None:
        if api.get_app(args["app"]) is None:
            raise _ToolError(f"Unknown app {args['app']!r}. Use list_apps.")
        return args["app"]
    raise _ToolError("Provide either 'program' (IR object) or 'app' (registered name).")


def call_tool(api: AgentAPI, name: str, args: dict):
    """Execute one MCP tool call and return a JSON-serializable payload."""
    if name == "list_primitives":
        return api.list_primitives()
    if name == "describe":
        return api.describe()
    if name == "create_app":
        return api.create_app(
            args["name"], args.get("inputs", []), args.get("nodes", []),
            args.get("outputs", {}), args.get("description", ""), args.get("components"))
    if name == "validate":
        return api.validate(_target(api, args))
    if name in ("execute", "explain"):
        result = api.execute(_target(api, args), args.get("inputs"), args.get("state"))
        return result["explains"] if name == "explain" else result
    if name == "diagnose":
        return api.diagnose(args["execution"])
    if name == "patch_app":
        return api.patch_app(args["name"], args["node_id"], args["changes"])
    if name == "register_component":
        return api.register_component(
            args["name"], args.get("inputs", []), args.get("nodes", []),
            args.get("outputs", {}), args.get("description", ""))
    if name == "register_app_as_component":
        return api.register_app_as_component(args["app"], args.get("component_name"))
    if name == "list_apps":
        return {"apps": api.list_apps()}
    if name == "list_components":
        return {"components": api.list_components()}
    if name == "get_app":
        program = api.get_app(args["name"])
        if program is None:
            raise _ToolError(f"Unknown app {args['name']!r}. Use list_apps.")
        return program
    raise _ToolError(f"Unknown tool {name!r}.")


def _ok(mid, result) -> dict:
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def _error(mid, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def handle_message(api: AgentAPI, msg: dict) -> dict | None:
    """Handle one JSON-RPC message. Returns None for notifications."""
    mid = msg.get("id")
    method = msg.get("method")
    if mid is None:  # notification (e.g. notifications/initialized)
        return None

    if method == "initialize":
        requested = (msg.get("params") or {}).get("protocolVersion")
        version = requested if requested in SUPPORTED_PROTOCOLS else PROTOCOL_VERSION
        return _ok(mid, {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": __version__},
            "instructions": INSTRUCTIONS,
        })
    if method == "ping":
        return _ok(mid, {})
    if method == "tools/list":
        return _ok(mid, {"tools": TOOLS})
    if method == "resources/list":
        return _ok(mid, {"resources": []})
    if method == "prompts/list":
        return _ok(mid, {"prompts": []})
    if method == "tools/call":
        params = msg.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        if name not in _TOOL_NAMES:
            return _ok(mid, {"content": [{"type": "text", "text": f"Unknown tool {name!r}."}], "isError": True})
        try:
            payload = call_tool(api, name, args)
            text = payload if isinstance(payload, str) else json.dumps(payload, indent=2, ensure_ascii=False, default=str)
            return _ok(mid, {"content": [{"type": "text", "text": text}]})
        except _ToolError as e:
            return _ok(mid, {"content": [{"type": "text", "text": str(e)}], "isError": True})
        except (KeyError, TypeError) as e:
            return _ok(mid, {"content": [{"type": "text", "text": f"Invalid arguments: {e}"}], "isError": True})
        except Exception as e:  # pragma: no cover - defensive
            return _ok(mid, {"content": [{"type": "text", "text": f"Internal error: {e}"}], "isError": True})

    return _error(mid, -32601, f"Method not found: {method}")


def _read_message(stream) -> dict | None:
    """Read one message from a binary stream (newline or Content-Length framed)."""
    while True:
        line = stream.readline()
        if not line:
            return None
        if not line.strip():
            continue
        if line.lower().startswith(b"content-length:"):
            try:
                length = int(line.split(b":", 1)[1].strip())
            except ValueError:
                return None
            while True:
                header = stream.readline()
                if not header or not header.strip():
                    break
            body = stream.read(length)
            return json.loads(body.decode("utf-8"))
        return json.loads(line.decode("utf-8"))


def serve(stdin=None, stdout=None, api: AgentAPI | None = None) -> None:
    """Run the stdio JSON-RPC loop (blocking until EOF)."""
    stdin = stdin or sys.stdin.buffer
    stdout = stdout or sys.stdout.buffer
    api = api or AgentAPI()
    while True:
        try:
            msg = _read_message(stdin)
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if msg is None:
            break
        response = handle_message(api, msg)
        if response is not None:
            stdout.write((json.dumps(response, ensure_ascii=False) + "\n").encode("utf-8"))
            stdout.flush()


def main() -> int:
    serve()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
