# Primitive Library Specification

66 primitives (v0.2), all unit-tested (`tests/test_primitives.py`) and
discoverable at runtime via `AgentAPI.list_primitives()` or the MCP
`list_primitives` tool — the agent never needs to guess this document.

## Design rules

1. **One behaviour per primitive.** Primitives do one thing and say what
   they do in `desc` (that text is what the debugger prints).
2. **Typed signatures.** Every primitive declares `(name, type, required)`
   inputs and an output type; the validator enforces them statically.
3. **Total errors.** Every failure is a `PrimitiveError` with a repair
   `hint` — never a bare Python exception or a stack trace.
4. **Purity by default.** Primitives that touch engine context
   (`state_*`, `emit`, `log`) are explicit; all others are pure
   functions of their args.
5. **No business logic smuggling.** Domain-flavoured primitives
   (`sum_line_total`, `check_stock`, `join_lookup`, `group_sum`) encode
   *generic* patterns; business policy (discount rates, thresholds,
   tiers) lives in the IR graph where agents and humans can see and
   change it.

## Catalogue (10 categories)

### arithmetic (11)
`add, sub, mul, div, mod, neg, abs, clamp, round, min, max` — numeric.
`div`/`mod` error on zero divisor with a hint.

### compare (6)
`eq, ne` (`any`), `lt, le, gt, ge` (ordered) → `bool`. Type-mismatched
ordering raises a hint instead of a Python `TypeError`.

### logic (6)
`and, or, not` (`bool`), `select(cond, then, otherwise)` (the dataflow
conditional), `is_null`, `is_empty`.

### string (8)
`concat` (`params.sep`), `upper, lower, trim, len, contains`,
`template` (fill `{name}` placeholders from args — one node composes a
whole message), `format_money`.

### data (10)
`get_field` (optional `default` arg), `get_index` (bounds-checked),
`count`, `sum_list`, `sum_field(items, field)`, `sum_line_total`,
`map_lookup` (optional default), `dict_build`, `list_build`
(`params.order`), `coalesce(a, b)`.

### iteration (9)
`filter_list(items, field, value)` (`params.op`: eq/ne/lt/le/gt/ge/
contains/in), `pluck(items, field)`, `group_sum(items, key, value)`,
`dedupe(items, field)`, `sort_by(items, field)` (`params.desc`),
`join_lookup(items, key, table)` (enrich maps from a lookup table),
`slice_list(items)` (`params.start/end`), `any_true(items, field)`,
`all_true(items, field)`.

These cover the common ETL shapes without introducing general loops.
Each validates the field's presence and type and raises a repair hint.

### validation (7)
`require_nonempty` (`params.name` in the error), `validate_email`,
`check_stock(items, inventory)`, `assert_true`, `fail_if`,
`require_fields(items, fields)` (schema enforcement over a batch),
`require_type(items, field, expected)` (runtime type enforcement).

### conversion (5)
`to_str, to_int, to_float, to_bool, to_money` — the way out of any
type-mismatch the validator reports.

### state (2)
`state_get(key)`, `state_set(key, value)` — the engine's key/value
store, seeded per execution and returned in the result. Components share
the caller's state.

### events (2)
`emit` (`params.event`, arg `payload`), `log` (`params.level`).

### composition (0 primitives; engine op)
`call` is a first-class node op, not a registry primitive:
`{"op": "call", "params": {"component": "name", "output": "optional"}}`.
See `docs/IR_SPEC.md#composition-components--call`.

## Adding a primitive (checklist)

1. Implement `func(ctx, args, params) -> value`, raising
   `PrimitiveError(message, hint)` on domain failure.
2. Declare signature + category + desc in `_PRIMITIVES`.
3. Add a unit test in `tests/test_primitives.py`.
4. Document it here. A primitive without a test and docs is not merged.

Future categories (reserved, not built): `file`/`network`/`database`
behind capability gates (Phase 5), and graph-level iteration.
