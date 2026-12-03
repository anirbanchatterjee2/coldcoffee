"""Contrast demo: the same dangling-reference typo in conventional Python.

Python has no static validator for this class of error, so the typo is a
runtime NameError *after* earlier work has already executed. There is no
node id, no repair hint, and no pre-run detection — the agent must read a
traceback and guess.

Run: python examples/python_failure_demo.py
"""

import json
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run_broken(events, users, min_amount=50):
    purchases = [e for e in events if e["kind"] == "purchase"]
    qualified = [e for e in purchases if e["amount"] >= min_amount]
    # Deliberate typo, equivalent to the IR fixture's dangling ref.
    enriched = [{**e, **users.get(e["user_id"], {})} for e in qualifed]
    return enriched


def main() -> None:
    inputs = json.loads((ROOT / "pipeline_inputs.json").read_text(encoding="utf-8"))
    print("Python equivalent: runtime failure")
    try:
        run_broken(**inputs)
    except NameError as exc:
        print(f"  type:    {type(exc).__name__}")
        print(f"  message: {exc}")
        tb = traceback.extract_tb(exc.__traceback__)[-1]
        print(f"  context: {Path(tb.filename).name}:{tb.lineno} in {tb.name}")
        print("  pre-run detection: none")
        print("  structured hint:   none")
        print("  work lost:         purchases/qualified were computed before the crash")
        print()
        print("Coldcoffee rejects the same typo before executing any node:")
        print("  node=n_enriched")
        print("  message=… unknown/future node 'n_qualifed'.")
        print("  hint=Nodes execute in order; only prior nodes may be referenced.")
        print()
        print("See examples/repair_demo.py for the 3-call repair loop.")
    else:  # pragma: no cover
        print("  unexpectedly succeeded")
        sys.exit(1)


if __name__ == "__main__":
    main()
