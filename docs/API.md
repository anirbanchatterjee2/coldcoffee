# API Reference

Coldcoffee exposes two interfaces over the same core:

1. **MCP stdio server** — the primary OSS distribution channel. Any MCP
   client (Claude Code, Cursor, OpenCode) gets the VM with no Python SDK.
2. **Python `AgentAPI`** — for embedding, tests, and orchestration.

Both speak plain dicts/JSON. Neither requires the agent to generate
source code.

## MCP server

### Run it

```bash
python -m agent_minimiser.mcp_server   # or: am-mcp
```

### Client config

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

If the package is not installed, use
`{"command": "python", "args": ["-m", "agent_minimiser.mcp_server"], "cwd": "/path/to/coldcoffee"}`.

### Tools

| Tool | Purpose |
|---|---|
| `list_primitives` | Typed catalogue of all 66 primitives |
| `describe` | Version, IR version, apps, components |
| `create_app` | Submit inputs/nodes/outputs; returns validation + hints |
| `validate` | Static validation only (inline program or registered app) |
| `execute` | Validate + execute; returns outputs, trace, events, state, explains, graph |
| `explain` | Execute and return only the markdown narrative |
| `diagnose` | Extract `{node, message, hint, action}` from a failed execution |
| `patch_app` | Merge changes into one node (the repair unit) |
| `register_component` | Validate and register a reusable subgraph |
| `register_app_as_component` | Promote an existing app to a component |
| `list_apps` / `list_components` | Inventory |
| `get_app` | Fetch a registered app's IR |

Validation and runtime failures are **structured results** (`ok: false`
with node + hint), not MCP `isError` responses. `isError` is reserved for
protocol/tool-usage mistakes, so agents can branch on domain outcomes.

### Example session

```
-> list_primitives
<- [{name: "filter_list", inputs: [...], category: "iteration"}, ...]

-> create_app {name: "tiny", inputs: [...], nodes: [...], outputs: {...}}
<- {valid: true, errors: []}

-> execute {app: "tiny", inputs: {a: 2, b: 3}}
<- {ok: true, outputs: {sum: 5}, trace: [...], explains: "## Execution…"}

-> validate {app: "purchase_pipeline"}      # broken fixture
<- {valid: false, errors: [{node: "n_enriched",
     message: "…unknown/future node 'n_qualifed'.",
     hint: "Nodes execute in order; only prior nodes may be referenced."}]}

-> patch_app {name: "purchase_pipeline", node_id: "n_enriched", changes: {...}}
<- {valid: true, errors: []}

-> execute {app: "purchase_pipeline", inputs: {...}}
<- {ok: true, outputs: {...}, trace: [...], explains: "## Execution…"}
```

## Python `AgentAPI`

### Discovery

```python
api.list_primitives()   # [{name, inputs, output, category, desc}]
api.describe()          # {platform, version, ir_version, primitives, apps, components}
api.list_apps(); api.list_components()
```

### Build → validate → execute

```python
api.create_app(name, inputs, nodes, outputs, description="", components=None)
api.load_app(program_dict)
api.get_app(name)
api.validate(program_dict_or_name)   # {valid, errors}
api.execute(program_dict_or_name, inputs, state=None)
# {ok, outputs, error, validation_errors, events, state, duration_ms,
#  trace, explains, graph}
```

A failed execution never throws; it returns `ok: False` with a
machine-readable `error {kind, node, op, message, hint}` and the trace of
what ran before the failure.

### Composition

```python
api.register_component(name, inputs, nodes, outputs, description="")
# -> {valid, errors, components}

api.register_app_as_component(app_name, component_name=None)
# -> {valid, errors, components}
```

Registered components are injected into every app at validation and
execution time. Invoke one as a node:

```json
{"id": "n_eu", "op": "call",
 "args": {"items": {"ref": "n_enriched"}, "region": {"const": "EU"}},
 "params": {"component": "region_summary", "output": "total"}}
```

### Repair loop

```python
res = api.execute("purchase_pipeline", inputs)
while not res["ok"]:
    diag = api.diagnose(res)          # {node, message, hint, action, ...}
    api.patch_app("purchase_pipeline", diag["node"], {"args": {...}})
    res = api.execute("purchase_pipeline", inputs)
```

`action` is `patch_node` (runtime), `create_app` (validation),
`fix_inputs` (missing input), or `none`.

### End-to-end demo

```python
from agent_minimiser import AgentAPI
import json, pathlib

api = AgentAPI()
api.load_app(json.loads(pathlib.Path("examples/pipeline.json").read_text()))
inputs = json.loads(pathlib.Path("examples/pipeline_inputs.json").read_text())
result = api.execute("purchase_pipeline", inputs)
assert result["ok"]
print(result["outputs"]["summary"])
print(result["explains"])        # nested component traces included
```

## CLI

```bash
python -m agent_minimiser.cli list
python -m agent_minimiser.cli demo
python -m agent_minimiser.cli pipeline
python -m agent_minimiser.cli validate examples/pipeline.json
python -m agent_minimiser.cli run examples/pipeline.json --inputs examples/pipeline_inputs.json
python -m agent_minimiser.cli explain examples/pipeline.json
python -m agent_minimiser.cli mcp
```

Exit codes: 0 ok, 1 validation/runtime failure, 2 usage/IO error.
