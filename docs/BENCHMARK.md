# Benchmark Report — IR vs conventional Python

Methodology lives in `agent_minimiser/benchmark.py`; rerun any time:

```
python -m agent_minimiser.benchmark
```

## Payload cost to construct (measured)

| Demo | IR chars | Python chars | IR approx. tokens | Python approx. tokens | Ratio |
|---|---|---|---|---|---|
| order_processing | 3,249 | 1,523 | 812 | 380 | **2.14× larger** |
| purchase_pipeline | 4,180 | 1,790 | 1,045 | 447 | **2.34× larger** |

**No token-savings claim is made.** For programs this small, JSON's
explicitness (every arg spelled as `{ref}/{input}/{const}`) costs more
than Python's terse syntax. Anyone claiming otherwise without measuring
is selling something.

## Behaviour equivalence (measured)

| Demo | Same outputs? | IR exec (ms) | Python exec (ms) | IR nodes |
|---|---|---|---|---|
| order_processing | ✅ | ~1.2 | ~1.3 | 16 |
| purchase_pipeline | ✅ | ~1.0 | ~1.6 | 15 + 3-node component |

Single-run timings are noisy; the engine is a Python interpreter, so
execution time is not the differentiator. Correctness equivalence is:
both implementations produce byte-identical outputs on the fixtures.

## Repair loop (measured, deterministic)

`examples/pipeline_broken.json` contains one deliberate dangling ref
(`n_qualifed`). The IR path:

```
call 1  load_app   -> valid=False
          node=n_enriched
          message=… unknown/future node 'n_qualifed'.
          hint=Nodes execute in order; only prior nodes may be referenced.
call 2  patch_app  -> valid=True
call 3  execute    -> ok=True, expected outputs
```

**3 structured calls. Zero nodes executed before validation. Zero
traceback parsing. Zero source edits.**

The Python baseline has no static validator; the equivalent typo is a
runtime `NameError` after partial execution. Run
`python examples/python_failure_demo.py` to see it: no node id, no hint,
no pre-run detection, and earlier work already spent. Counting the agent
turns needed to diagnose it requires a live agent run, so we report
**N/A** rather than inventing a number. The deterministic IR side is
3 calls.

## Component reuse (measured)

`region_summary` defines 3 nodes and is invoked twice in the pipeline:

- 6 node executions from one 3-node definition.
- A new caller adds **one** `call` node per use, not 3 duplicated nodes.
- The component is validated once; every invocation reuses that proof.

This is the structural reason composition should win at scale: definition
cost is amortized, invocation cost is O(1) nodes.

## Where the IR should win at scale (hypotheses, not claims)

1. **Modify cost.** Editing an IR graph is a `patch_app` of one node;
   editing Python is re-emitting or hand-editing a file. Agents spend
   most tokens on modification, not first drafts.
2. **Reuse.** The 66-primitive registry and registered components are
   paid for once across every app; Python re-derives helpers per file.
3. **Repair iterations.** Each structured hint replaces a
   traceback-reading + guess-edit cycle. Track *repairs to working*, not
   first-try tokens.
4. **Fleets.** Many apps sharing primitives/components should show a
   crossover where IR payload per app falls below Python.

## Metrics still to measure (Phase 6)

- Tokens to *modify* (not just construct) under realistic agent runs.
- Repair-iteration counts and time-to-working.
- Larger-program crossover point.
- Memory and concurrency behavior.
- Human time-to-understand with vs without `explain`.

Until those exist, the thesis is **"measured mechanics, unproven
economics at scale"** — and this harness is the instrument that will
prove or disprove it.
