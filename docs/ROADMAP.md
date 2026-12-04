# Roadmap & Status

Living status board for the project brief's 6 phases. "Done" means
tests exist and pass (`python -m pytest`), not merely "written."

## Phase 1 — Research and Architecture ✅ DONE

- [x] Problem statement and design principles (`docs/ARCHITECTURE.md`)
- [x] Overlap/novelty/hardest-problems analysis (`docs/ARCHITECTURE.md`)
- [x] Positioning vs LangGraph/CrewAI, sandboxes, tool calling (`docs/POSITIONING.md`)
- [x] IR schema + execution semantics (`docs/IR_SPEC.md`)
- [x] Primitive library design (`docs/PRIMITIVES.md`)

## Phase 2 — Minimal Execution Engine ✅ DONE

- [x] IR (`agent_minimiser/ir.py`) + type system (`types.py`)
- [x] Primitive registry — 66 primitives, 10 categories (`primitives.py`)
- [x] Static validation, 8+ check classes (`ir.py`)
- [x] Deterministic execution engine + traces (`engine.py`)
- [x] Test suite — 59 tests (`tests/`)
- [x] Working demos: order processing + purchase pipeline (`examples/`)

## Phase 3 — Agent Integration ✅ DONE (OSS slice)

- [x] In-process `AgentAPI`: create/load/validate/execute/patch/diagnose (`agent_api.py`)
- [x] **MCP stdio server** — `list_primitives`, `create_app`, `validate`,
      `execute`, `explain`, `diagnose`, `patch_app`, `register_component`,
      `register_app_as_component`, inventory tools (`mcp_server.py`)
- [x] Repair loop proven end-to-end (`examples/repair_demo.py`, tests)
- [x] **Subgraph composition**: `components` + `op: "call"`, nested traces,
      cycle detection, output selection, app→component promotion
- [x] Realistic pipeline demo with a deliberate broken fixture
- [ ] Persistent app store + versioning/rollback
- [ ] HTTP transport alongside MCP
- [ ] More demos (stateful workflows, error-containment scopes)

## Phase 4 — Human Interface 🔶 PARTIAL

- [x] `explain()` narrative (nested component steps) + text graph (`debugger.py`)
- [ ] Web explorer: view IR, traces, state, history
- [ ] Graphviz/SVG execution-graph visualizer
- [ ] Human intervention hooks (approve/edit-and-resume)

## Phase 5 — Advanced Runtime ⬜ NOT STARTED

- [ ] Concurrency + execution-plan optimization (parallel DAG scheduling)
- [ ] Persistent state + durable execution
- [ ] Capability-gated OS/file/network/DB primitives + quotas
- [ ] Rust core (only if profiling justifies it)
- [ ] Distributed execution evaluation

## Phase 6 — Benchmarking 🔶 PARTIAL

- [x] Harness + honest results for two demos (`benchmark.py`, `docs/BENCHMARK.md`)
- [x] Deterministic repair-cost measurement (3 calls)
- [x] Component-reuse measurement
- [ ] Modify/repair token metrics under live agent runs
- [ ] Larger-program crossover study
- [ ] Human-comprehension study (IR+explain vs reading Python)

## Deliberately deferred

- **Compact surface syntax / LLM-facing DSL.** JSON remains canonical for
  the validator and engine. A terser surface only makes sense after MCP
  and composition see real use; designing syntax now would optimize the
  wrong thing.
- **Graph loops / branch-join merge nodes.** Iteration primitives cover
  the common ETL shapes without the debugger cost.
- **Container sandboxing.** The VM runs in-process and exposes only typed
  primitives; OS capabilities arrive in Phase 5 behind gates.

## Decision log

- **2026-12-04 — MCP is the distribution channel, not an SDK.** Zero-install
  adoption for Claude Code/Cursor/OpenCode beats asking developers to
  learn another Python client. Structured validation errors stay tool
  results (not `isError`) so agents can branch on domain outcomes.
- **2026-12-04 — Composition is a node op, not a syntax feature.**
  `{"op": "call", "params": {"component": ...}}` reuses the existing arg
  model, keeps validation total, and nests traces naturally.
- **2026-12-04 — Keep JSON canonical; defer surface syntax.** See above.
- **2026-11-08 — Python prototype, modular monolith, linear SSA schedule.**
  Graph-parallel execution deferred until loop/guard semantics are proven.
- **2026-11-08 — `money` as float-backed but distinct.** Exact-Decimal
  money is right long-term but overkill before the economics are known.
- **2026-11-08 — No OS capabilities yet.** Smallest secure surface first.
