"""Realistic pipeline demo: schema enforcement, components, repair loop."""

import json
from pathlib import Path

from agent_minimiser.agent_api import AgentAPI
from agent_minimiser.engine import Engine

ROOT = Path(__file__).resolve().parent.parent
PIPELINE = json.loads((ROOT / "examples" / "pipeline.json").read_text(encoding="utf-8"))
BROKEN = json.loads((ROOT / "examples" / "pipeline_broken.json").read_text(encoding="utf-8"))
INPUTS = json.loads((ROOT / "examples" / "pipeline_inputs.json").read_text(encoding="utf-8"))

EXPECTED = {
    "summary": "Processed 4 qualified purchases; EU $370.00, US $580.00; tier standard.",
    "tier": "standard",
    "eu_revenue": 370,
    "us_revenue": 580,
    "qualified_count": 4,
    "status": "completed",
}


def test_pipeline_validates():
    assert Engine().validate(PIPELINE).ok


def test_pipeline_executes_with_components():
    r = Engine().execute(PIPELINE, INPUTS)
    assert r.ok
    assert r.outputs == EXPECTED
    assert r.state["last_pipeline_run"] == 4
    assert r.events[0]["event"] == "pipeline_completed"
    # Both region calls ran the component subgraph.
    calls = [t for t in r.trace if t.op == "call"]
    assert len(calls) == 2
    assert all(len(c.children) == 3 for c in calls)


def test_broken_pipeline_caught_before_execution():
    v = Engine().validate(BROKEN)
    assert not v.ok
    err = next(e for e in v.errors if e["node"] == "n_enriched")
    assert "unknown/future node" in err["message"]
    assert err["hint"]

    r = Engine().execute(BROKEN, INPUTS)
    assert not r.ok
    assert r.error["kind"] == "validation"
    assert r.trace == []  # nothing executed


def test_repair_loop_three_calls():
    api = AgentAPI()
    loaded = api.load_app(BROKEN)
    assert not loaded["valid"]

    fixed = api.patch_app(
        "purchase_pipeline", "n_enriched",
        {"args": {"items": {"ref": "n_qualified"}, "key": {"const": "user_id"},
                  "table": {"input": "users"}}},
    )
    assert fixed["valid"]

    res = api.execute("purchase_pipeline", INPUTS)
    assert res["ok"] and res["outputs"] == EXPECTED


def test_runtime_schema_error_names_node_and_hint():
    bad = dict(INPUTS, events=[{"user_id": "u1", "kind": "purchase"}])  # missing amount
    r = Engine().execute(PIPELINE, bad)
    assert not r.ok
    assert r.error["node"] == "n_fields"
    assert "missing required fields" in r.error["message"]
    assert "amount" in r.error["hint"]


def test_runtime_type_error_names_node_and_hint():
    bad = dict(INPUTS, events=[{"user_id": "u1", "kind": "purchase", "amount": "12"}])
    r = Engine().execute(PIPELINE, bad)
    assert not r.ok
    assert r.error["node"] == "n_amounts"
    assert "expected float" in r.error["message"]


def test_python_baseline_matches_ir():
    ns: dict = {}
    path = ROOT / "examples" / "pipeline_baseline.py"
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), ns)
    py = ns["run_pipeline"](**INPUTS)
    assert py == EXPECTED


def test_broken_fixture_differs_only_by_typo():
    """Guard against the fixture drifting into a different demo."""
    fixed_enriched = next(n for n in PIPELINE["nodes"] if n["id"] == "n_enriched")
    broken_enriched = next(n for n in BROKEN["nodes"] if n["id"] == "n_enriched")
    assert fixed_enriched["args"]["items"] == {"ref": "n_qualified"}
    assert broken_enriched["args"]["items"] == {"ref": "n_qualifed"}
    assert PIPELINE["components"] == BROKEN["components"]
