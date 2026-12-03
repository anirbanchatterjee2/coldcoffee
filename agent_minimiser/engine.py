"""Execution engine — validates, schedules, executes, and traces IR programs.

The engine is deliberately model-independent: it takes a plain IR dict,
validates it statically, resolves inputs, runs each node in order,
and returns a structured result with a per-node trace.  Composition
(``op: "call"``) runs a validated component subgraph as one node and
nests its trace under the call, so the semantic debugger can show both
the high-level step and its internals.

Concurrency, JIT, and persistence remain future work (see
docs/ARCHITECTURE.md); v0.1 executes deterministically in order, which
is also the execution plan (topological order by construction).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from .ir import CALL_OP, validate_program
from .primitives import REGISTRY, Context, PrimitiveError


@dataclass
class NodeTrace:
    id: str
    op: str
    status: str  # "ok" | "skipped" | "error"
    inputs: dict
    output: Any = None
    error: str = ""
    hint: str = ""
    desc: str = ""
    duration_ms: float = 0.0
    children: list["NodeTrace"] = field(default_factory=list)


def _trace_to_dict(t: NodeTrace) -> dict:
    return {
        "id": t.id, "op": t.op, "status": t.status, "inputs": t.inputs,
        "output": t.output, "error": t.error, "hint": t.hint,
        "desc": t.desc, "duration_ms": round(t.duration_ms, 3),
        "children": [_trace_to_dict(c) for c in t.children],
    }


@dataclass
class ExecutionResult:
    ok: bool
    outputs: dict
    trace: list[NodeTrace] = field(default_factory=list)
    error: dict | None = None
    events: list = field(default_factory=list)
    state: dict = field(default_factory=dict)
    duration_ms: float = 0.0
    program_name: str = ""
    validation_errors: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "program": self.program_name,
            "outputs": self.outputs,
            "error": self.error,
            "validation_errors": self.validation_errors,
            "events": self.events,
            "state": self.state,
            "duration_ms": round(self.duration_ms, 3),
            "trace": [_trace_to_dict(t) for t in self.trace],
        }


class Engine:
    """Deterministic single-threaded executor with component calls."""

    def validate(self, program: dict):
        return validate_program(program)

    def execute(self, program: dict, inputs: dict | None = None, state: dict | None = None) -> ExecutionResult:
        t0 = time.perf_counter()

        v = validate_program(program)
        if not v.ok:
            return ExecutionResult(
                ok=False, outputs={}, error={"kind": "validation", "message": "Program failed static validation."},
                validation_errors=v.errors, duration_ms=(time.perf_counter() - t0) * 1000,
                program_name=program.get("name", "<unnamed>"),
            )

        ctx = Context(state=dict(state or {}))
        components = program.get("components") or {}
        return self._run_body(program, dict(inputs or {}), ctx, t0, components)

    def _run_body(self, program: dict, inputs: dict, ctx: Context, t0: float,
                  components: dict | None = None) -> ExecutionResult:
        env: dict[str, Any] = {}
        for spec in program.get("inputs", []):
            name = spec["name"]
            if name in inputs:
                env[name] = inputs[name]
            elif "default" in spec:
                env[name] = spec["default"]
            elif spec.get("required", True):
                return ExecutionResult(
                    ok=False, outputs={},
                    error={"kind": "input", "message": f"Missing required input '{name}'.",
                           "node": None, "hint": f"Provide '{name}' in the inputs payload."},
                    duration_ms=(time.perf_counter() - t0) * 1000,
                    program_name=program.get("name", ""),
                )
            else:
                env[name] = None

        trace: list[NodeTrace] = []
        # Components live on the top-level program; thread that map through
        # recursive calls so a component may call another component.
        components = components if components is not None else (program.get("components") or {})

        def resolve(arg) -> Any:
            if "const" in arg:
                return arg["const"]
            if "input" in arg:
                return env.get(arg["input"])
            return env.get(arg["ref"])

        for node in program.get("nodes", []):
            nid = node["id"]
            op = node["op"]
            desc = node.get("desc", "")
            params = node.get("params", {}) or {}
            nt0 = time.perf_counter()
            resolved = {k: resolve(a) for k, a in node.get("args", {}).items()}

            # Conditional execution (guard).  Skipped nodes produce
            # params.on_skip (default null) without calling the primitive.
            if "guard" in node:
                if not resolve(node["guard"]):
                    out = params.get("on_skip")
                    env[nid] = out
                    trace.append(NodeTrace(nid, op, "skipped", resolved, out, desc=desc,
                                           duration_ms=(time.perf_counter() - nt0) * 1000))
                    continue

            if op == CALL_OP:
                comp_name = params.get("component")
                comp = components.get(comp_name)
                if comp is None:  # defensive: validation should have caught this
                    return self._fail(trace, nid, op, resolved, desc, nt0, t0, ctx, program,
                                      f"Unknown component {comp_name!r}.", "Validation should have rejected this.")
                sub = self._run_body(comp, resolved, ctx, t0, components)
                if not sub.ok:
                    inner = sub.error or {}
                    msg = inner.get("message", "component failed")
                    hint = inner.get("hint", "")
                    trace.append(NodeTrace(
                        nid, op, "error", resolved, None,
                        error=f"In component '{comp_name}': {msg}", hint=hint, desc=desc,
                        children=sub.trace, duration_ms=(time.perf_counter() - nt0) * 1000))
                    return ExecutionResult(
                        ok=False, outputs={}, trace=trace,
                        error={"kind": "runtime", "node": nid, "op": op, "component": comp_name,
                               "inner_node": inner.get("node"),
                               "message": f"In component '{comp_name}': {msg}", "hint": hint},
                        events=ctx.events, state=ctx.state,
                        duration_ms=(time.perf_counter() - t0) * 1000,
                        program_name=program.get("name", ""),
                    )
                out = sub.outputs
                out_sel = params.get("output")
                if out_sel is not None:
                    out = out.get(out_sel)
                elif len(out) == 1:
                    out = next(iter(out.values()))
                env[nid] = out
                trace.append(NodeTrace(nid, op, "ok", resolved, out, desc=desc,
                                       children=sub.trace, duration_ms=(time.perf_counter() - nt0) * 1000))
                continue

            prim = REGISTRY[op]
            try:
                out = prim.func(ctx, resolved, params)
                env[nid] = out
                trace.append(NodeTrace(nid, op, "ok", resolved, out, desc=desc,
                                       duration_ms=(time.perf_counter() - nt0) * 1000))
            except PrimitiveError as e:
                hint = getattr(e, "hint", "") or ""
                trace.append(NodeTrace(nid, op, "error", resolved, None,
                                       error=str(e), hint=hint, desc=desc,
                                       duration_ms=(time.perf_counter() - nt0) * 1000))
                return ExecutionResult(
                    ok=False, outputs={}, trace=trace,
                    error={"kind": "runtime", "node": nid, "op": op, "message": str(e), "hint": hint},
                    events=ctx.events, state=ctx.state,
                    duration_ms=(time.perf_counter() - t0) * 1000,
                    program_name=program.get("name", ""),
                )

        outputs = {name: resolve(arg) for name, arg in program.get("outputs", {}).items()}
        return ExecutionResult(
            ok=True, outputs=outputs, trace=trace, events=ctx.events, state=ctx.state,
            duration_ms=(time.perf_counter() - t0) * 1000,
            program_name=program.get("name", ""),
        )

    @staticmethod
    def _fail(trace, nid, op, resolved, desc, nt0, t0, ctx, program, message, hint):
        trace.append(NodeTrace(nid, op, "error", resolved, None, error=message, hint=hint,
                               desc=desc, duration_ms=(time.perf_counter() - nt0) * 1000))
        return ExecutionResult(
            ok=False, outputs={}, trace=trace,
            error={"kind": "runtime", "node": nid, "op": op, "message": message, "hint": hint},
            events=ctx.events, state=ctx.state,
            duration_ms=(time.perf_counter() - t0) * 1000,
            program_name=program.get("name", ""),
        )
