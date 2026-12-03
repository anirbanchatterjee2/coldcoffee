# Positioning

**Coldcoffee is a deterministic, statically validated execution VM for
agent-authored workflows.**

Agents compile intent into a typed graph (IR), the VM validates the whole
graph *before* running it, then executes deterministically and returns a
structured trace. It is not a language, an IDE, a code compressor, or an
AI coding assistant.

> Repo name: `coldcoffee`. Platform name: Agent Minimiser. They are the
> same project; "Coldcoffee" is the OSS distribution, "Agent Minimiser"
> is the architecture thesis.

## Why developers should care

Open source is won on **developer ergonomics and reliability**, not
micro-optimizations. A new framework must remove a real pain. Coldcoffee
removes three:

1. **The traceback loop.** Agents write Python, it fails mid-run, they
   parse a stack trace, guess, and retry. Coldcoffee rejects bad graphs
   before execution and returns `{node, message, hint}` — one structured
   repair, not a debugging session.
2. **The orchestration boilerplate.** LangGraph/CrewAI make humans
   hardcode the workflow graph in Python. Here the *agent* constructs and
   composes the graph at runtime, and can promote a validated subgraph
   into a reusable primitive.
3. **The sandbox tax.** Python execution sandboxes (E2B, Modal) spin up
   containers, expose arbitrary code, and return messy failures.
   Coldcoffee runs in-process, exposes only typed primitives, and never
   executes agent-written source.

## How it compares

| Alternative | How it works | Where Coldcoffee wins |
|---|---|---|
| **LangGraph / CrewAI** | Humans hardcode the workflow graph in Python | Agents construct and compose the graph dynamically; validation and traces are built in |
| **Python sandboxes (E2B / Modal)** | Agents write arbitrary Python; runtime returns tracebacks | In-process, zero-container execution with pre-run validation and structured repair hints |
| **Raw tool calling** | Agent burns an LLM turn per step | Agent compiles a multi-step plan once; the VM executes it deterministically |
| **WASM / JVM** | Humans compile source to bytecode | The artifact is agent-authored data; no source, no compiler, per-node semantics for debugging |

## The honest economics

Measured on two demos (`python -m agent_minimiser.benchmark`):

| Demo | IR payload | Python payload | Ratio |
|---|---|---|---|
| order_processing | 812 approx. tokens | 380 | **2.14× larger** |
| purchase_pipeline | 1,045 approx. tokens | 447 | **2.34× larger** |

**Coldcoffee does not win on raw construction tokens for small programs.**
We say so in the README and benchmark. The wins are:

- **Pre-run validation:** a dangling ref is caught at `n_enriched` before
  any node runs; Python surfaces the equivalent as a runtime `NameError`
  after partial execution.
- **Deterministic repair:** 3 structured calls (validate → patch →
  execute) to go from broken to correct. No traceback parsing, no source
  edit, no sandbox restart.
- **Reuse:** a 3-node component invoked twice yields 6 node executions
  from one definition; a new caller adds **one** `call` node, not three.
- **Trace for free:** every run records per-node inputs/outputs, nested
  component internals, events, and state. Python records nothing unless
  the author adds logging (more code, more tokens).

The thesis to prove is **total cost of construct → validate → execute →
repair → reuse**, not first-draft token count. `docs/BENCHMARK.md` is the
instrument that will prove or disprove it.

## Go-to-market moves (this release)

### 1. MCP is the distribution channel — ✅ implemented

No Python SDK to learn. Any MCP client (Claude Code, Cursor, OpenCode)
plugs in and immediately gets primitive discovery, graph submission,
pre-run repair hints, and deterministic execution. See
`docs/API.md#mcp-server`.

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

### 2. A demo that is painful in Python — ✅ implemented

`examples/pipeline.json` is a branching ETL: schema enforcement, filtering,
joins, regional rollups, tiering, events, and state. `pipeline_broken.json`
contains one deliberate dangling ref. `examples/repair_demo.py` shows the
3-call repair loop; `examples/python_failure_demo.py` shows the same typo
in Python failing at runtime with no hint; `pipeline_baseline.py` is the
Python equivalent.

### 3. Subgraph composition as the killer feature — ✅ implemented

A validated subgraph can be registered as a component and invoked as one
node (`op: "call"`). Compile a 15-step workflow once; next time it is one
line. Components can be promoted from existing apps
(`register_app_as_component`), and calls nest their traces for debugging.

### 4. Surface syntax — ⬜ deliberately deferred

JSON remains the canonical IR for the validator and engine. A compact
LLM-facing DSL only makes sense after the MCP server and composition are
proven in real use. Do not spend weeks on syntax before distribution.

## What "good" looks like for OSS adoption

- A developer adds the MCP server in one config block and runs a graph
  within five minutes.
- The first failed graph produces a one-line hint the agent can fix
  without human help.
- The second graph reuses a component from the first.
- The benchmark is reproducible and honest, so engineers trust the claims.

## Non-goals (for now)

- Replacing the OS kernel or shipping a container runtime.
- Being a general-purpose programming language.
- Compressing source code.
- Claiming token savings that have not been measured.
