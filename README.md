# Coldcoffee

**A deterministic, statically validated execution VM for agent-authored workflows.**

Agents compile intent into a typed graph (IR); Coldcoffee validates the
whole graph *before* running it, executes deterministically, and returns
a structured trace. No conventional source code as the primary artifact.

> Coldcoffee is the OSS distribution of the **Agent Minimiser**
> architecture. Python implements the VM (a prototype choice); the
> applications themselves are pure IR.

## Why it exists

Agents today write Python, it fails mid-run, and they burn turns parsing
tracebacks. Coldcoffee replaces that loop with:

- **Pre-run validation** — dangling refs, type mismatches, unknown ops,
  and component cycles are rejected before a single node executes, with
  `{node, message, hint}` repair hints.
- **Deterministic execution** — the VM, not the model, decides semantics.
- **Subgraph composition** — compile a workflow once, register it as a
  component, invoke it as one node forever.
- **Free traces** — every run records per-node I/O, nested component
  internals, events, and state, plus a markdown narrative.

## Quick start

```bash
pip install -e .[dev]
python -m pytest tests -q                 # 59 tests
python -m agent_minimiser.cli list        # 66 typed primitives
python -m agent_minimiser.cli demo        # order processing
python -m agent_minimiser.cli pipeline    # branching ETL + components
python examples/repair_demo.py            # 3-call repair loop
python examples/python_failure_demo.py    # the same typo in Python: runtime NameError
python -m agent_minimiser.benchmark       # honest IR-vs-Python numbers
```

## Use it from any MCP client (Claude Code, Cursor, OpenCode)

```json
{
  "mcpServers": {
    "coldcoffee": {
      "command": "am-mcp",
      "args": []
    }
  }
}
```

Then the agent has tools: `list_primitives`, `create_app`, `validate`,
`execute`, `diagnose`, `patch_app`, `register_component`,
`register_app_as_component`, and more. Copy-paste config:
`examples/mcp_config.json`. See `docs/API.md`.

## The demo in 30 seconds

An agent composes IR nodes from 66 verified primitives:

```json
{"id": "n_subtotal", "op": "sum_line_total",
 "args": {"items": {"input": "items"}},
 "desc": "Subtotal = sum of price x qty"}
```

A realistic pipeline adds schema enforcement, filtering, joins, and a
reusable regional-rollup component:

```json
{"id": "n_eu", "op": "call",
 "args": {"items": {"ref": "n_enriched"}, "region": {"const": "EU"}},
 "params": {"component": "region_summary", "output": "total"},
 "desc": "EU revenue via reusable component"}
```

Break a ref and validation stops the run cold:

```
node=n_enriched
message=program: Arg 'items' references unknown/future node 'n_qualifed'.
hint=Nodes execute in order; only prior nodes may be referenced.
```

Patch that one node, execute, done — 3 structured calls, no traceback.

## Honest benchmark

| Demo | IR payload | Python payload | Ratio |
|---|---|---|---|
| order_processing | 812 approx. tokens | 380 | 2.14× larger |
| purchase_pipeline | 1,045 approx. tokens | 447 | 2.34× larger |

**No token-savings claim for small demos.** Coldcoffee wins on pre-run
validation, structured repair, deterministic traces, and component reuse.
Read `docs/BENCHMARK.md` for the measured trade-offs.

## Status

| Area | Status |
|---|---|
| IR v0.2 + validator + engine + traces | ✅ Implemented, tested |
| 66 primitives / 10 categories | ✅ Implemented, tested |
| Subgraph components (`op: "call"`) | ✅ Implemented, tested |
| MCP stdio server | ✅ Implemented, tested |
| Order + pipeline demos, broken-repair demo | ✅ Works end-to-end |
| Semantic debugger (nested narrative + text graph) | 🔶 Web explorer next |
| OS capabilities / concurrency / Rust core | ⬜ Phase 5, seam reserved |
| Compact surface syntax | ⬜ Deliberately deferred |

## Docs

- `docs/POSITIONING.md` — why this exists, how it compares, OSS strategy
- `docs/FUNDING_BRIEF.md` — plain-language problem, solution, and funding case for decision makers
- `docs/ARCHITECTURE.md` — feasibility, overlap, novelty, hardest problems
- `docs/IR_SPEC.md` — IR v0.2 schema, components, execution semantics
- `docs/PRIMITIVES.md` — typed primitive catalogue
- `docs/API.md` — Python API, MCP server, repair loop
- `docs/BENCHMARK.md` — measured IR-vs-Python costs
- `docs/ROADMAP.md` — phase status and decision log

## Layout

```
agent_minimiser/   ir, types, primitives, engine, debugger, agent_api, mcp_server, cli, benchmark
examples/          pipeline.json, pipeline_broken.json, order_processing.json,
                   *_baseline.py, repair_demo.py, inputs
tests/             engine, primitives, composition, pipeline, MCP, demo (59 tests)
docs/              positioning, architecture, IR spec, primitives, API, benchmark, roadmap
```

MIT licensed. Built incrementally per `docs/ROADMAP.md`.
