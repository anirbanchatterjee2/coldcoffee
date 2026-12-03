"""Subgraph composition: components, call nodes, nested traces, cycles."""

from agent_minimiser.agent_api import AgentAPI
from agent_minimiser.engine import Engine

engine = Engine()

ITEMS = [
    {"region": "EU", "amount": 120},
    {"region": "US", "amount": 80},
    {"region": "EU", "amount": 250},
]


def _program(multi_output=False, output_sel=None):
    comp_outputs = ({"total": {"ref": "c_s"}, "count": {"ref": "c_c"}}
                    if multi_output else {"total": {"ref": "c_s"}})
    comp_nodes = [
        {"id": "c_f", "op": "filter_list",
         "args": {"items": {"input": "items"}, "field": {"const": "region"},
                  "value": {"input": "region"}}},
        {"id": "c_s", "op": "sum_field",
         "args": {"items": {"ref": "c_f"}, "field": {"const": "amount"}}},
    ]
    if multi_output:
        comp_nodes.append({"id": "c_c", "op": "count", "args": {"items": {"ref": "c_f"}}})
    params = {"component": "region_summary"}
    if output_sel:
        params["output"] = output_sel
    return {
        "version": "0.2", "name": "comp_demo",
        "inputs": [{"name": "items", "type": "list"}, {"name": "region", "type": "str"}],
        "components": {"region_summary": {
            "inputs": [{"name": "items", "type": "list"}, {"name": "region", "type": "str"}],
            "nodes": comp_nodes, "outputs": comp_outputs}},
        "nodes": [{"id": "n_call", "op": "call",
                   "args": {"items": {"input": "items"}, "region": {"input": "region"}},
                   "params": params}],
        "outputs": {"result": {"ref": "n_call"}},
    }


def test_component_validates_and_executes():
    p = _program()
    assert engine.validate(p).ok
    r = engine.execute(p, {"items": ITEMS, "region": "EU"})
    assert r.ok and r.outputs["result"] == 370


def test_call_trace_is_nested():
    p = _program()
    r = engine.execute(p, {"items": ITEMS, "region": "US"})
    assert r.ok
    call = r.trace[0]
    assert call.op == "call" and call.status == "ok"
    assert [c.id for c in call.children] == ["c_f", "c_s"]
    d = r.to_dict()
    assert d["trace"][0]["children"][0]["id"] == "c_f"


def test_multi_output_returns_map_and_selection_unwraps():
    p = _program(multi_output=True)
    r = engine.execute(p, {"items": ITEMS, "region": "EU"})
    assert r.ok and r.outputs["result"] == {"total": 370, "count": 2}

    p2 = _program(multi_output=True, output_sel="count")
    r2 = engine.execute(p2, {"items": ITEMS, "region": "EU"})
    assert r2.ok and r2.outputs["result"] == 2


def test_unknown_component_rejected():
    p = _program()
    p["nodes"][0]["params"]["component"] = "nope"
    v = engine.validate(p)
    assert not v.ok and any("unknown component" in e["message"].lower() for e in v.errors)


def test_missing_component_arg_rejected():
    p = _program()
    del p["nodes"][0]["args"]["region"]
    v = engine.validate(p)
    assert not v.ok and any("Missing required arg 'region'" in e["message"] for e in v.errors)


def test_unknown_component_output_rejected():
    p = _program(multi_output=True, output_sel="nope")
    v = engine.validate(p)
    assert not v.ok and any("has no output" in e["message"] for e in v.errors)


def test_component_cycle_rejected():
    p = {
        "version": "0.2", "name": "cyc", "inputs": [], "nodes": [], "outputs": {},
        "components": {
            "a": {"inputs": [], "nodes": [{"id": "x", "op": "call", "args": {}, "params": {"component": "b"}}], "outputs": {}},
            "b": {"inputs": [], "nodes": [{"id": "y", "op": "call", "args": {}, "params": {"component": "a"}}], "outputs": {}},
        },
    }
    v = engine.validate(p)
    assert not v.ok and any("cycle" in e["message"].lower() for e in v.errors)


def test_runtime_failure_inside_component_propagates():
    p = _program()
    # Component filters then sums; a non-numeric amount must fail with a hint.
    r = engine.execute(p, {"items": [{"region": "EU", "amount": "oops"}], "region": "EU"})
    assert not r.ok
    assert r.error["component"] == "region_summary"
    assert r.error["inner_node"] == "c_s"
    assert r.error["hint"]
    assert r.trace[0].children[0].id == "c_f"


def test_optional_component_input_uses_default():
    p = _program()
    p["components"]["region_summary"]["inputs"] = [
        {"name": "items", "type": "list"},
        {"name": "region", "type": "str", "required": False, "default": "EU"},
    ]
    del p["nodes"][0]["args"]["region"]
    assert engine.validate(p).ok
    # The caller's region input is ignored; the component default applies.
    r = engine.execute(p, {"items": ITEMS, "region": "US"})
    assert r.ok and r.outputs["result"] == 370


def test_component_can_call_another_component():
    """Nested composition: a component body invokes another component.

    Validation accepts it (top-level component map); execution must thread
    that same map through the recursive body run, not look for a
    ``components`` section on the component itself.
    """
    program = {
        "version": "0.2", "name": "nested",
        "inputs": [{"name": "items", "type": "list"}],
        "components": {
            "region_total": {
                "inputs": [{"name": "items", "type": "list"},
                           {"name": "region", "type": "str"}],
                "nodes": [
                    {"id": "f", "op": "filter_list",
                     "args": {"items": {"input": "items"}, "field": {"const": "region"},
                              "value": {"input": "region"}}},
                    {"id": "s", "op": "sum_field",
                     "args": {"items": {"ref": "f"}, "field": {"const": "amount"}}},
                ],
                "outputs": {"total": {"ref": "s"}},
            },
            "eu_total": {
                "inputs": [{"name": "items", "type": "list"}],
                "nodes": [
                    {"id": "eu", "op": "call",
                     "args": {"items": {"input": "items"}, "region": {"const": "EU"}},
                     "params": {"component": "region_total"}},
                ],
                "outputs": {"total": {"ref": "eu"}},
            },
        },
        "nodes": [{"id": "n", "op": "call", "args": {"items": {"input": "items"}},
                   "params": {"component": "eu_total"}}],
        "outputs": {"total": {"ref": "n"}},
    }
    assert engine.validate(program).ok
    r = engine.execute(program, {"items": ITEMS})
    assert r.ok and r.outputs["total"] == 370
    # Outer call -> eu_total body call -> region_total body nodes.
    outer = r.trace[0]
    inner = outer.children[0]
    assert inner.op == "call"
    assert [c.id for c in inner.children] == ["f", "s"]


def test_register_component_for_reuse():
    api = AgentAPI()
    reg = api.register_component(
        "region_summary",
        [{"name": "items", "type": "list"}, {"name": "region", "type": "str"}],
        [{"id": "c_f", "op": "filter_list",
          "args": {"items": {"input": "items"}, "field": {"const": "region"},
                   "value": {"input": "region"}}},
         {"id": "c_s", "op": "sum_field",
          "args": {"items": {"ref": "c_f"}, "field": {"const": "amount"}}}],
        {"total": {"ref": "c_s"}},
    )
    assert reg["valid"]

    app = api.create_app(
        "rollup",
        [{"name": "items", "type": "list"}, {"name": "region", "type": "str"}],
        [{"id": "n", "op": "call",
          "args": {"items": {"input": "items"}, "region": {"input": "region"}},
          "params": {"component": "region_summary"}}],
        {"total": {"ref": "n"}},
    )
    assert app["valid"]
    res = api.execute("rollup", {"items": ITEMS, "region": "EU"})
    assert res["ok"] and res["outputs"]["total"] == 370


def test_promote_app_to_component():
    api = AgentAPI()
    base = api.create_app(
        "base_total",
        [{"name": "items", "type": "list"}],
        [{"id": "n", "op": "sum_field",
          "args": {"items": {"input": "items"}, "field": {"const": "amount"}}}],
        {"total": {"ref": "n"}},
    )
    assert base["valid"]
    promoted = api.register_app_as_component("base_total")
    assert promoted["valid"] and "base_total" in promoted["components"]

    consumer = api.create_app(
        "consumer",
        [{"name": "items", "type": "list"}],
        [{"id": "n", "op": "call", "args": {"items": {"input": "items"}},
          "params": {"component": "base_total"}}],
        {"total": {"ref": "n"}},
    )
    assert consumer["valid"]
    res = api.execute("consumer", {"items": ITEMS})
    assert res["ok"] and res["outputs"]["total"] == 450
