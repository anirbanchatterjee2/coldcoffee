"""Agent-facing API — the machine-readable construction interface.

This is the boundary the AI agent drives; it speaks plain dicts/JSON.
Every method returns structured data an agent can act on, including
validation errors *with repair hints* for the repair loop.

Composition is first-class: an agent can validate a subgraph once,
register it as a reusable component, and then invoke it as a single
``op: "call"`` node from any application — the core token-saving move.

Example repair loop::

    api = AgentAPI()
    app = api.create_app("order", inputs, nodes, outputs)
    res = api.execute(app, inputs)
    while not res["ok"]:
        patch = api.diagnose(res)          # pinpoint + hint
        app = api.patch_app("order", patch["node"], {"args": {...}})
        res = api.execute("order", inputs)
"""

from __future__ import annotations

import copy
import json

from . import __version__
from .debugger import explain, render_graph_text
from .engine import Engine
from .primitives import list_primitives

IR_VERSION = "0.2"


class AgentAPI:
    def __init__(self):
        self._engine = Engine()
        self._apps: dict[str, dict] = {}        # name -> authored program
        self._components: dict[str, dict] = {}  # name -> reusable subgraph

    # -- discovery -----------------------------------------------------
    def list_primitives(self) -> list[dict]:
        return list_primitives()

    def list_apps(self) -> list[str]:
        return sorted(self._apps)

    def list_components(self) -> list[str]:
        return sorted(self._components)

    def describe(self) -> dict:
        return {
            "platform": "agent-minimiser",
            "version": __version__,
            "ir_version": IR_VERSION,
            "primitives": len(list_primitives()),
            "apps": sorted(self._apps),
            "components": sorted(self._components),
        }

    # -- internal ------------------------------------------------------
    def _prepare(self, program: dict) -> dict:
        """Deep copy and inject globally registered components.

        App-local components win over global ones with the same name.
        """
        p = copy.deepcopy(program)
        if self._components:
            merged = dict(self._components)
            merged.update(p.get("components") or {})
            p["components"] = merged
        return p

    def _result(self, name: str, prepared: dict, v) -> dict:
        return {"name": name, "valid": v.ok, "errors": v.errors, "program": prepared}

    # -- construction --------------------------------------------------
    def create_app(self, name: str, inputs: list, nodes: list, outputs: dict,
                   description: str = "", components: dict | None = None) -> dict:
        """Create (or replace) an application from structured parts."""
        program = {"version": IR_VERSION, "name": name, "description": description,
                   "inputs": inputs, "nodes": nodes, "outputs": outputs}
        if components:
            program["components"] = copy.deepcopy(components)
        self._apps[name] = copy.deepcopy(program)
        prepared = self._prepare(program)
        return self._result(name, prepared, self._engine.validate(prepared))

    def load_app(self, program: dict) -> dict:
        name = program.get("name", "<unnamed>")
        self._apps[name] = copy.deepcopy(program)
        prepared = self._prepare(program)
        return self._result(name, prepared, self._engine.validate(prepared))

    def get_app(self, name: str) -> dict | None:
        return copy.deepcopy(self._apps.get(name))

    def patch_app(self, name: str, node_id: str, changes: dict) -> dict:
        """Structured edit: merge ``changes`` into one node (the repair unit)."""
        program = self._apps.get(name)
        if program is None:
            return {"valid": False, "errors": [{"node": node_id, "message": f"Unknown app {name!r}.",
                                                "hint": "create_app or load_app first."}]}
        for node in program.get("nodes", []):
            if node["id"] == node_id:
                node.update(copy.deepcopy(changes))
                break
        else:
            return {"valid": False, "errors": [{"node": node_id, "message": f"Unknown node {node_id!r}.",
                                                "hint": "List nodes via get_app."}]}
        prepared = self._prepare(program)
        return self._result(name, prepared, self._engine.validate(prepared))

    # -- composition ---------------------------------------------------
    def register_component(self, name: str, inputs: list, nodes: list, outputs: dict,
                           description: str = "") -> dict:
        """Validate a subgraph and register it for reuse via ``op: "call"``."""
        body = {"inputs": inputs, "nodes": nodes, "outputs": outputs, "description": description}
        probe = {"version": IR_VERSION, "name": f"__component_probe__:{name}",
                 "inputs": [], "nodes": [], "outputs": {},
                 "components": {**self._components, name: body}}
        v = self._engine.validate(probe)
        if v.ok:
            self._components[name] = copy.deepcopy(body)
        return {"name": name, "valid": v.ok, "errors": v.errors,
                "components": sorted(self._components)}

    def register_app_as_component(self, app_name: str, component_name: str | None = None) -> dict:
        """Promote an existing validated app into a reusable component."""
        program = self._apps.get(app_name)
        if program is None:
            return {"valid": False, "errors": [{"node": None, "message": f"Unknown app {app_name!r}.",
                                                "hint": "create_app or load_app first."}]}
        name = component_name or app_name
        local = program.get("components") or {}
        body = {"inputs": program.get("inputs", []), "nodes": program.get("nodes", []),
                "outputs": program.get("outputs", {}), "description": program.get("description", "")}
        # Validate before mutating the registry: app-local components must
        # remain visible to the promoted body, but a failed promotion must
        # not leak partial state.
        probe = {"version": IR_VERSION, "name": f"__component_probe__:{name}",
                 "inputs": [], "nodes": [], "outputs": {},
                 "components": {**self._components, **local, name: body}}
        v = self._engine.validate(probe)
        if v.ok:
            merged = dict(self._components)
            merged.update(local)
            merged[name] = copy.deepcopy(body)
            self._components = merged
        return {"name": name, "valid": v.ok, "errors": v.errors,
                "components": sorted(self._components)}

    # -- execution -----------------------------------------------------
    def validate(self, program: dict | str) -> dict:
        if isinstance(program, str):
            name = program
            program = self._apps.get(name)
            if program is None:
                return {"valid": False, "errors": [{"node": None, "message": f"Unknown app {name!r}.", "hint": ""}]}
        prepared = self._prepare(program)
        v = self._engine.validate(prepared)
        return {"valid": v.ok, "errors": v.errors}

    def execute(self, program: dict | str, inputs: dict | None = None, state: dict | None = None) -> dict:
        if isinstance(program, str):
            name = program
            program = self._apps.get(name)
            if program is None:
                # Consistent with validate(): unknown apps are structured
                # results, not exceptions, so a repair loop never crashes.
                return {
                    "ok": False, "program": name, "outputs": {},
                    "error": {"kind": "usage", "node": None,
                              "message": f"Unknown app {name!r}.",
                              "hint": "Use list_apps, or load_app/create_app first."},
                    "validation_errors": [], "events": [], "state": {},
                    "duration_ms": 0.0, "trace": [],
                    "explains": f"Unknown app {name!r}.", "graph": "",
                }
        prepared = self._prepare(program)
        result = self._engine.execute(prepared, inputs, state)
        d = result.to_dict()
        d["explains"] = explain(result, inputs, prepared.get("name", ""))
        d["graph"] = render_graph_text(prepared)
        return d

    def diagnose(self, execution: dict) -> dict:
        """Extract the repair action from a failed execution dict."""
        if execution.get("ok"):
            return {"node": None, "message": "", "hint": "", "action": "none"}
        err = execution.get("error") or {}
        trace = execution.get("trace") or []

        # Static validation halts before any trace exists; surface the first
        # concrete error (with its hint) so the agent can repair immediately.
        if err.get("kind") == "validation":
            verrs = execution.get("validation_errors") or []
            first = verrs[0] if verrs else {}
            return {
                "node": first.get("node"),
                "message": first.get("message", err.get("message", "")),
                "hint": first.get("hint", ""),
                "action": "create_app",
                "errors": verrs,
            }

        def find_failed(nodes):
            for t in nodes:
                if t["status"] == "error":
                    return t
                found = find_failed(t.get("children") or [])
                if found:
                    return found
            return None

        failed = find_failed(trace) or {}
        return {
            "node": err.get("node") or failed.get("id"),
            "message": err.get("message", ""),
            "hint": err.get("hint") or failed.get("hint", ""),
            "component": err.get("component"),
            "inner_node": err.get("inner_node"),
            "action": "patch_node" if err.get("kind") == "runtime" else "fix_inputs",
        }

    # -- serialization -------------------------------------------------
    def to_json(self, program: dict | str) -> str:
        if isinstance(program, str):
            program = self._apps[program]
        return json.dumps(program, indent=2, sort_keys=True)

    def from_json(self, text: str) -> dict:
        return json.loads(text)
