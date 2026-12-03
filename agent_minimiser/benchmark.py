"""Benchmark harness: IR construction/repair cost vs conventional Python.

Measures reproducible proxies for the same behaviour expressed two ways:
  A. Coldcoffee IR (``examples/*.json``)
  B. Conventional Python (``examples/*_baseline.py`` / ``order_processing.py``)

Reports payload size (chars / approx. tokens = chars/4), behaviour
equivalence, execution time, component reuse, and the deterministic
repair-loop call count. It deliberately does **not** claim LLM-turn
savings that require a live agent run — see docs/BENCHMARK.md.

Run: ``python -m agent_minimiser.benchmark``
"""

from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EX = ROOT / "examples"

DEMOS = [
    {
        "name": "order_processing",
        "ir": EX / "order_processing.json",
        "py": EX / "order_processing.py",
        "py_func": "process_order",
        "inputs": EX / "order_inputs.json",
    },
    {
        "name": "purchase_pipeline",
        "ir": EX / "pipeline.json",
        "py": EX / "pipeline_baseline.py",
        "py_func": "run_pipeline",
        "inputs": EX / "pipeline_inputs.json",
    },
]


def approx_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _run_python(path: Path, func: str, inputs: dict):
    ns: dict = {}
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), ns)
    return ns[func](**inputs)


def _repair_cost(api, broken_path: Path, inputs: dict) -> dict:
    """Count the deterministic calls needed to go broken -> executing."""
    calls = 0
    broken = json.loads(broken_path.read_text(encoding="utf-8"))
    loaded = api.load_app(broken)
    calls += 1
    if loaded["valid"]:
        return {"calls": calls, "note": "fixture unexpectedly valid"}
    first = loaded["errors"][0]
    api.patch_app(
        "purchase_pipeline", "n_enriched",
        {"args": {"items": {"ref": "n_qualified"}, "key": {"const": "user_id"},
                  "table": {"input": "users"}}},
    )
    calls += 1
    result = api.execute("purchase_pipeline", inputs)
    calls += 1
    return {"calls": calls, "node": first["node"], "message": first["message"],
            "hint": first["hint"], "repaired_ok": result["ok"]}


def main() -> None:
    from .agent_api import AgentAPI

    api = AgentAPI()

    print("=== Payload cost to construct (lower is cheaper) ===")
    print(f"{'demo':<22} {'IR chars':>9} {'PY chars':>9} {'IR tok':>7} {'PY tok':>7} {'IR/PY':>6}")
    payload = {}
    for d in DEMOS:
        ir_text = d["ir"].read_text(encoding="utf-8")
        py_text = d["py"].read_text(encoding="utf-8")
        ir_t, py_t = approx_tokens(ir_text), approx_tokens(py_text)
        payload[d["name"]] = (ir_t, py_t)
        print(f"{d['name']:<22} {len(ir_text):>9} {len(py_text):>9} "
              f"{ir_t:>7} {py_t:>7} {ir_t / py_t:>6.2f}x")

    print("\n=== Behaviour equivalence + execution ===")
    print(f"{'demo':<22} {'match':>6} {'IR ms':>8} {'PY ms':>8} {'nodes':>6}")
    for d in DEMOS:
        program = json.loads(d["ir"].read_text(encoding="utf-8"))
        inputs = json.loads(d["inputs"].read_text(encoding="utf-8"))
        t0 = time.perf_counter()
        ir_res = api.execute(program, inputs)
        ir_ms = (time.perf_counter() - t0) * 1000
        t0 = time.perf_counter()
        py_res = _run_python(d["py"], d["py_func"], inputs)
        py_ms = (time.perf_counter() - t0) * 1000
        match = ir_res["ok"] and ir_res["outputs"] == py_res
        print(f"{d['name']:<22} {'yes' if match else 'NO':>6} {ir_ms:>8.2f} "
              f"{py_ms:>8.2f} {len(program['nodes']):>6}")
        if not match:
            print(f"  IR: {ir_res['outputs']}\n  PY: {py_res}")

    print("\n=== Component reuse (purchase_pipeline) ===")
    program = json.loads((EX / "pipeline.json").read_text(encoding="utf-8"))
    comp = program["components"]["region_summary"]
    invocations = sum(1 for n in program["nodes"] if n["op"] == "call")
    print(f"  component '{'region_summary'}' defines {len(comp['nodes'])} nodes; "
          f"invoked {invocations}x -> {len(comp['nodes']) * invocations} node executions "
          f"from one definition.")
    print(f"  A new caller adds one node per use (op 'call'), not {len(comp['nodes'])} nodes.")

    print("\n=== Repair loop (pipeline_broken) ===")
    inputs = json.loads((EX / "pipeline_inputs.json").read_text(encoding="utf-8"))
    repair = _repair_cost(AgentAPI(), EX / "pipeline_broken.json", inputs)
    print(f"  deterministic calls: {repair['calls']} (validate, patch, execute)")
    print(f"  caught before execution at node: {repair.get('node')}")
    print(f"  message: {repair.get('message')}")
    print(f"  hint:    {repair.get('hint')}")
    print(f"  repaired and executed: {repair.get('repaired_ok')}")
    print("  Python baseline: no static validator; the equivalent typo surfaces")
    print("  as a runtime NameError/traceback after partial execution (N/A to")
    print("  count deterministically without a live agent run).")

    print("\n=== Honest summary ===")
    for name, (ir_t, py_t) in payload.items():
        verdict = "larger" if ir_t > py_t else "smaller"
        print(f"  {name}: IR payload is {ir_t / py_t:.2f}x {verdict} than Python.")
    print("  IR does not win on raw payload for small demos. It wins on")
    print("  pre-run validation, structured repair, deterministic traces, and")
    print("  component reuse — measured above, not assumed.")


if __name__ == "__main__":
    main()
