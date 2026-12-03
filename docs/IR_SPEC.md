# IR Specification (v0.2)

The Intermediate Representation is the platform's contract between agent
and engine. It is a **versioned JSON object** — no custom syntax. If you
can read JSON you can read (and write) an IR program.

Version 0.2 adds **components** and the `call` op. Programs that use
neither remain valid at `"version": "0.1"`.

## Program schema

```jsonc
{
  "version": "0.2",                       // "0.1" or "0.2"
  "name": "purchase_pipeline",
  "description": "…",                     // optional, human-only
  "inputs": [
    {"name": "events", "type": "list", "required": true},
    {"name": "min_amount", "type": "float", "required": false, "default": 50}
  ],
  "components": {                          // optional reusable subgraphs
    "region_summary": {
      "description": "Filter to one region and total it.",
      "inputs": [{"name": "items", "type": "list"},
                 {"name": "region", "type": "str"}],
      "nodes": [ … ],
      "outputs": {"total": {"ref": "c_total"}}
    }
  },
  "nodes": [
    {
      "id": "n_eu",                       // unique; also the SSA variable
      "op": "call",                       // primitive op or "call"
      "args": {"items": {"ref": "n_enriched"}, "region": {"const": "EU"}},
      "params": {"component": "region_summary", "output": "total"},
      "guard": {"ref": "n_has_data"},     // optional bool Arg: skip if false
      "desc": "EU revenue via component"  // optional, for the debugger
    }
  ],
  "outputs": {"eu_revenue": {"ref": "n_eu"}}   // name -> Arg
}
```

### Args (values flowing into a node)

Every argument is exactly one of:

| Kind | Form | Meaning |
|---|---|---|
| Input | `{"input": "<name>"}` | A declared program/component input |
| Ref | `{"ref": "<node-id>"}` | A prior node's output (SSA; forward refs invalid) |
| Const | `{"const": <literal>}` | An embedded JSON literal |

### Types (closed set)

`str`, `int`, `float`, `money`, `bool`, `list`, `map`, `void`, `any`.
Numeric types are mutually compatible for validation (they share float
runtime semantics). `money` is float-backed in v0.2; exact decimals are
future work. `any` is the escape hatch for untyped/composed values.

## Composition (`components` + `call`)

A **component** is a reusable subgraph with its own inputs, nodes, and
outputs. Components live in the top-level `components` map and may call
each other (but not transitively cycle).

Invoke one as a node:

```jsonc
{"id": "n_eu", "op": "call",
 "args": {"items": {"ref": "n_enriched"}, "region": {"const": "EU"}},
 "params": {"component": "region_summary", "output": "total"}}
```

Call semantics:

1. `args` are resolved and bound to the component's declared inputs
   (required inputs must be supplied; optional inputs fall back to their
   declared `default`; unknown args are rejected).
2. The component body executes in a fresh environment but **shares the
   engine context**, so `state_set` / `emit` inside a component affect the
   caller's state and events.
3. `params.output` selects one named output. With exactly one output the
   value is unwrapped automatically. With multiple outputs and no
   selector, the call returns a `map` of outputs.
4. The component's trace is nested under the call node (`children`), so
   the debugger can show both the high-level step and its internals.
5. A failure inside a component propagates with `component` and
   `inner_node` in the error, plus the primitive's repair hint.

Components can be defined inline (per app) or registered globally through
the Agent API, which injects them at validation/execution time. An
existing app can be promoted to a component with
`register_app_as_component`.

## Execution semantics (order of operations)

1. **Validate.** Static checks run before any node executes:
   unknown op, dangling ref, duplicate id, missing required arg, type
   mismatch, unknown component, missing component arg, unknown component
   output, and component call cycles. Any failure halts with
   `validation_errors` and executes **zero** nodes.
2. **Bind inputs.** Supplied value wins; else `default`; else error if
   `required`; else `null`.
3. **Execute in order.** Each node resolves its args, then either executes
   its primitive, runs its component, or — if a `guard` is present and
   false — is *skipped* (output = `params.on_skip`, default null, trace
   status `skipped`). Nodes after the first failure never run.
4. **Collect outputs.** Each output Arg is resolved from the final env.
5. **Trace everything.** Every node records status, resolved inputs,
   output, duration, and (for calls) nested children.

## Control flow in v0.2

- ✅ Dataflow conditionals: `select(cond, then, otherwise)`.
- ✅ Node-level conditionals: `guard` (skip-to-default).
- ✅ Reusable subroutines: `call` on a validated component.
- ✅ Early failure: any primitive may raise a domain error and halt.
- ❌ General loops over subgraphs (use `filter_list` / `group_sum` /
  `sum_*` iteration primitives).
- ❌ Visual branch-join graphs with merge nodes.
- ❌ Concurrency / parallelism (Phase 5).

These gaps are deliberate: each makes the IR bigger and the debugger
harder, and none is needed to prove the thesis.

## Versioning and evolution

`version` must be `"0.1"` or `"0.2"`; unknown versions are rejected, never
coerced. A future version must (a) accept prior programs, (b) add only new
ops/fields, (c) never change the meaning of an existing op. The JSON files
in `examples/` are conformance fixtures: tests fail if the built-in
program and the checked-in file diverge.

## Worked example

```jsonc
{"id": "n_subtotal", "op": "sum_line_total",
 "args": {"items": {"input": "items"}},
 "desc": "Subtotal = sum of price x qty"}
```

means: "look up the `items` input (a list of `{sku, price, qty}` maps),
sum `price × qty` over it, store the result where later nodes can
reference it as `n_subtotal`." The engine interprets this mechanically;
the `desc` is what the human debugger prints.

Full programs: `examples/order_processing.json` (16 nodes) and
`examples/pipeline.json` (15 nodes + a 3-node component invoked twice).
