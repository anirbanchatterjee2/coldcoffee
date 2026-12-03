"""Intermediate Representation (IR) schema and static validator.

A program is a JSON-serializable dict::

    {
      "version": "0.2",
      "name": "order_processing",
      "description": "...",
      "inputs":  [{"name": "order_id", "type": "str", "required": true}],
      "nodes":   [{"id": "n_subtotal", "op": "sum_line_total",
                   "args": {"items": {"input": "items"}}, "desc": "Sum price*qty"}],
      "outputs": {"confirmation": {"ref": "n_msg"}, "total": {"ref": "n_total"}},
      "components": {                      // optional, reusable subgraphs
        "region_summary": {
          "inputs":  [{"name": "items", "type": "list"}],
          "nodes":   [...],
          "outputs": {"total": {"ref": "n_total"}}
        }
      }
    }

Arg kinds (exactly one key per arg):
  - ``{"input": "<input-name>"}``  – read a program input
  - ``{"ref": "<node-id>"}``       – read a prior node's output
  - ``{"const": <literal>}``       – embed a literal

Composition: a node with ``"op": "call"`` and
``"params": {"component": "<name>"}`` executes a component subgraph as a
single node.  ``params.output`` selects one output; with exactly one
output it is unwrapped automatically; otherwise the call returns a map.

An optional node field ``guard`` (an Arg evaluating to bool) adds
conditional execution: when false the node is *skipped* and its output is
``params.on_skip`` (default null).

Validation is static and total: unknown ops, dangling refs, duplicate
ids, missing required args, type mismatches, unknown components, and
component call cycles are reported *before* any execution, each with a
repair hint for the agent repair loop.
"""

from __future__ import annotations

from .primitives import REGISTRY
from .types import TYPES, are_compatible, check_literal, python_type_of

ARG_KINDS = ("input", "ref", "const")
IR_VERSIONS = ("0.1", "0.2")
CALL_OP = "call"

# Ops that legitimately accept args beyond their declared signature.
VARIADIC_OPS = {"dict_build", "list_build", "template", "emit", "get_field", "map_lookup"}


class ValidationResult:
    def __init__(self, errors: list[dict] | None = None):
        self.errors: list[dict] = errors or []

    @property
    def ok(self) -> bool:
        return not self.errors

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        return f"ValidationResult(ok={self.ok}, errors={self.errors})"


def _err(node: str | None, message: str, hint: str = "") -> dict:
    return {"node": node, "message": message, "hint": hint}


def _arg_kind(arg) -> str | None:
    if not isinstance(arg, dict) or len(arg) != 1:
        return None
    kind = next(iter(arg))
    return kind if kind in ARG_KINDS else None


def validate_program(program: dict) -> ValidationResult:
    """Statically validate ``program`` (including its components)."""
    return _Validator().run(program)


class _Validator:
    def __init__(self):
        self.errors: list[dict] = []
        self.comps: dict = {}
        self.sigs: dict[str, dict] = {}
        self.visiting: list[str] = []

    def run(self, program: dict) -> ValidationResult:
        if not isinstance(program, dict):
            return ValidationResult([_err(None, "Program must be a JSON object.",
                                          "Emit the full program dict per docs/IR_SPEC.md.")])

        if program.get("version") not in IR_VERSIONS:
            self.errors.append(_err(
                None, f"Unsupported IR version: {program.get('version')!r}.",
                'Set "version": "0.2" (or "0.1" for legacy programs).'))

        comps = program.get("components", {})
        if comps is None:
            comps = {}
        if not isinstance(comps, dict):
            self.errors.append(_err(None, "components must be a map of name -> component.",
                                    'e.g. {"region_summary": {"inputs": [...], "nodes": [...], "outputs": {...}}}'))
            comps = {}
        self.comps = comps

        for cname in list(comps):
            self._component_sig(cname)

        self._body(program, context=None, is_component=False)
        return ValidationResult(self.errors)

    # -- components ----------------------------------------------------
    def _component_sig(self, cname: str) -> dict:
        """Validate a component body and return {inputs, outputs} type maps."""
        if cname in self.sigs:
            return self.sigs[cname]
        if cname in self.visiting:
            self.errors.append(_err(
                cname, f"Component call cycle detected at '{cname}'.",
                "Components may call each other but not transitively cycle; break the loop."))
            sig = {"inputs": {}, "outputs": {}}
            self.sigs[cname] = sig
            return sig

        comp = self.comps.get(cname)
        if not isinstance(comp, dict):
            self.errors.append(_err(cname, f"Component '{cname}' must be a map with inputs/nodes/outputs.",
                                    'e.g. {"inputs": [], "nodes": [...], "outputs": {...}}'))
            sig = {"inputs": {}, "outputs": {}}
            self.sigs[cname] = sig
            return sig
        if "components" in comp:
            self.errors.append(_err(cname, "A component cannot contain its own 'components' section.",
                                    "Define shared components once at the top level."))

        self.visiting.append(cname)
        info = self._body(comp, context=cname, is_component=True)
        self.visiting.pop()

        outputs = {oname: info["output_types"].get(oname, "any")
                   for oname in (comp.get("outputs") or {})}
        required = {}
        for inp in comp.get("inputs", []) or []:
            if isinstance(inp, dict) and "name" in inp:
                required[inp["name"]] = inp.get("required", True)
        sig = {"inputs": info["input_types"], "required": required, "outputs": outputs}
        self.sigs[cname] = sig
        return sig

    # -- bodies (program or component) ---------------------------------
    def _body(self, program: dict, context: str | None, is_component: bool) -> dict:
        inputs = program.get("inputs", [])
        nodes = program.get("nodes", [])
        outputs = program.get("outputs", {})
        label = f"component '{context}'" if context else "program"

        if not isinstance(inputs, list) or not isinstance(nodes, list) or not isinstance(outputs, dict):
            self.errors.append(_err(context, f"{label}: inputs/nodes must be lists, outputs must be a map.",
                                    "Use the AgentAPI: create_app(name, inputs, nodes, outputs)."))
            return {"input_types": {}, "output_types": {}, "node_types": {}}

        input_types: dict[str, str] = {}
        for inp in inputs:
            if not isinstance(inp, dict) or "name" not in inp:
                self.errors.append(_err(context, f"{label}: Malformed input {inp!r}.",
                                        "Each input needs {name, type}."))
                continue
            name = inp["name"]
            if name in input_types:
                self.errors.append(_err(context, f"{label}: Duplicate input name {name!r}.",
                                        "Input names must be unique."))
            t = inp.get("type", "any")
            if t not in TYPES:
                self.errors.append(_err(name, f"{label}: unknown input type {t!r}.",
                                        f"Use one of {', '.join(TYPES)}."))
                t = "any"
            input_types[name] = t

        node_types: dict[str, str] = {}
        seen: set[str] = set()

        def resolve_type(arg) -> str | None:
            kind = _arg_kind(arg)
            if kind == "input":
                return input_types.get(arg["input"])
            if kind == "ref":
                return node_types.get(arg["ref"])
            if kind == "const":
                return python_type_of(arg["const"])
            return None

        for node in nodes:
            if not isinstance(node, dict) or "id" not in node or "op" not in node:
                self.errors.append(_err(context, f"{label}: Malformed node {node!r}.",
                                        "Each node needs {id, op, args}."))
                continue
            nid = node["id"]
            if nid in seen:
                self.errors.append(_err(nid, f"{label}: Duplicate node id {nid!r}.",
                                        "Node ids must be unique."))
            args = node.get("args", {})
            if not isinstance(args, dict):
                self.errors.append(_err(nid, f"{label}: args must be a map.",
                                        "Map each param name to an Arg."))
                args = {}
            params = node.get("params", {}) or {}
            op = node["op"]

            if op == CALL_OP:
                self._validate_call(node, nid, args, params, seen, input_types, resolve_type, label, node_types)
            else:
                self._validate_primitive_node(node, nid, op, args, seen, input_types, resolve_type, label, node_types)

            # Guard, if present, must be a bool-producing Arg.
            if "guard" in node:
                if _arg_kind(node["guard"]) is None:
                    self.errors.append(_err(nid, f"{label}: Guard must be exactly one of input/ref/const.",
                                            'e.g. "guard": {"ref": "n_lt"}'))
                else:
                    gt = resolve_type(node["guard"])
                    if gt is not None and not are_compatible(gt, "bool"):
                        self.errors.append(_err(nid, f"{label}: Guard has type {gt!r}, expected bool.",
                                                "Produce the guard with a comparison op."))

            # Current node becomes referencable only *after* its args are
            # checked, so self-references are rejected as future refs.
            seen.add(nid)

        output_types: dict[str, str] = {}
        for oname, oarg in outputs.items():
            kind = _arg_kind(oarg)
            if kind is None:
                self.errors.append(_err(None, f"{label}: Output {oname!r} must be exactly one of input/ref/const.",
                                        "Map each output name to an Arg."))
                continue
            if kind == "input" and oarg["input"] not in input_types:
                self.errors.append(_err(None, f"{label}: Output {oname!r} references unknown input {oarg['input']!r}.",
                                        "Fix the input name."))
            elif kind == "ref" and oarg["ref"] not in seen:
                self.errors.append(_err(None, f"{label}: Output {oname!r} references unknown node {oarg['ref']!r}.",
                                        "Fix the ref or add the node."))
            output_types[oname] = resolve_type(oarg) or "any"

        for inp_name in input_types:
            if inp_name in seen:
                self.errors.append(_err(inp_name, f"{label}: Node id {inp_name!r} collides with an input name.",
                                        "Rename the node or input."))

        return {"input_types": input_types, "output_types": output_types, "node_types": node_types}

    def _validate_primitive_node(self, node, nid, op, args, prior, input_types, resolve_type, label, node_types):
        prim = REGISTRY.get(op)
        if prim is None:
            self.errors.append(_err(nid, f"{label}: Unknown op {op!r}.",
                                    f"Valid ops (see list_primitives): {', '.join(sorted(REGISTRY)[:12])}…"))
            node_types[nid] = "any"
            return
        node_types[nid] = prim.output
        declared = {n: (t, req) for n, t, req in prim.inputs}
        for pname, (ptype, required) in declared.items():
            if required and pname not in args:
                self.errors.append(_err(nid, f"{label}: Missing required arg '{pname}' for op {op!r}.",
                                        f"Spec: {', '.join(f'{n}:{t}' for n, t, _ in prim.inputs)}."))
            elif pname in args:
                self._check_arg(nid, pname, args[pname], ptype, prior, input_types, resolve_type, label)
        for extra in args:
            if extra not in declared and op not in VARIADIC_OPS:
                self.errors.append(_err(nid, f"{label}: unknown arg '{extra}' for op {op!r}.",
                                        f"Spec: {', '.join(f'{n}:{t}' for n, t, _ in prim.inputs)}."))

    def _validate_call(self, node, nid, args, params, prior, input_types, resolve_type, label, node_types):
        comp_name = params.get("component")
        if not comp_name:
            self.errors.append(_err(nid, f"{label}: call node requires params.component.",
                                    'e.g. "params": {"component": "region_summary"}'))
            node_types[nid] = "any"
            return
        if comp_name not in self.comps:
            self.errors.append(_err(nid, f"{label}: unknown component {comp_name!r}.",
                                    f"Known components: {', '.join(self.comps) or '(none)'}."))
            node_types[nid] = "any"
            return

        sig = self._component_sig(comp_name)
        for pname, ptype in sig["inputs"].items():
            if pname not in args:
                if sig["required"].get(pname, True):
                    self.errors.append(_err(nid, f"{label}: Missing required arg '{pname}' for component {comp_name!r}.",
                                            f"Component inputs: {', '.join(f'{n}:{t}' for n, t in sig['inputs'].items())}."))
            else:
                self._check_arg(nid, pname, args[pname], ptype, prior, input_types, resolve_type, label)
        for extra in args:
            if extra not in sig["inputs"]:
                self.errors.append(_err(nid, f"{label}: unknown arg '{extra}' for component {comp_name!r}.",
                                        f"Component inputs: {', '.join(sig['inputs']) or '(none)'}."))

        out_sel = params.get("output")
        if out_sel is not None:
            if out_sel not in sig["outputs"]:
                self.errors.append(_err(nid, f"{label}: component {comp_name!r} has no output {out_sel!r}.",
                                        f"Outputs: {', '.join(sig['outputs']) or '(none)'}."))
                node_types[nid] = "any"
            else:
                node_types[nid] = sig["outputs"][out_sel]
        elif len(sig["outputs"]) == 1:
            node_types[nid] = next(iter(sig["outputs"].values()))
        else:
            node_types[nid] = "map"

    def _check_arg(self, nid, pname, arg, expected, prior, input_types, resolve_type, label):
        kind = _arg_kind(arg)
        prefix = f"{label}: " if label else ""
        if kind is None:
            self.errors.append(_err(nid, f"{prefix}Arg '{pname}' must be exactly one of input/ref/const.",
                                    'e.g. "qty": {"input": "items"} or "limit": {"const": 3}'))
            return
        if kind == "input" and arg["input"] not in input_types:
            self.errors.append(_err(nid, f"{prefix}Arg '{pname}' references unknown input {arg['input']!r}.",
                                    f"Known inputs: {', '.join(input_types) or '(none)'}"))
            return
        if kind == "ref" and arg["ref"] not in prior:
            self.errors.append(_err(nid, f"{prefix}Arg '{pname}' references unknown/future node {arg['ref']!r}.",
                                    "Nodes execute in order; only prior nodes may be referenced."))
            return
        got = resolve_type(arg)
        if got is not None and not are_compatible(got, expected):
            self.errors.append(_err(nid, f"{prefix}Arg '{pname}' has type {got!r}, expected {expected!r}.",
                                    "Convert with to_str/to_int/to_float or fix the producing node."))
        if kind == "const" and not check_literal(arg["const"], expected):
            self.errors.append(_err(nid, f"{prefix}Literal for '{pname}' doesn't match {expected!r}.",
                                    "Fix the literal or the op choice."))
