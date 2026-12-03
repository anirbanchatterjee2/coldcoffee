"""Repair-loop demo: a dangling ref is caught *before* execution, patched
in one structured edit, then executed — three tool calls total.

Run: python examples/repair_demo.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))

from agent_minimiser import AgentAPI  # noqa: E402


def main() -> None:
    api = AgentAPI()
    broken = json.loads((ROOT / "pipeline_broken.json").read_text(encoding="utf-8"))
    inputs = json.loads((ROOT / "pipeline_inputs.json").read_text(encoding="utf-8"))

    print("=" * 72)
    print("CALL 1 — load + validate the broken program")
    print("=" * 72)
    loaded = api.load_app(broken)
    print(f"valid={loaded['valid']}")
    for err in loaded["errors"]:
        print(f"  node={err['node']}")
        print(f"  message={err['message']}")
        print(f"  hint={err['hint']}")
    assert not loaded["valid"], "the broken fixture should fail validation"

    print()
    print("=" * 72)
    print("CALL 2 — patch the single bad arg (the repair unit)")
    print("=" * 72)
    fixed = api.patch_app(
        "purchase_pipeline",
        "n_enriched",
        {"args": {"items": {"ref": "n_qualified"}, "key": {"const": "user_id"},
                  "table": {"input": "users"}}},
    )
    print(f"valid={fixed['valid']}  errors={len(fixed['errors'])}")
    assert fixed["valid"]

    print()
    print("=" * 72)
    print("CALL 3 — execute deterministically")
    print("=" * 72)
    result = api.execute("purchase_pipeline", inputs)
    print(f"ok={result['ok']}  duration_ms={result['duration_ms']}")
    for key, value in result["outputs"].items():
        print(f"  {key} = {value!r}")
    print()
    print(result["explains"])

    print()
    print("Repair cost: 3 structured calls (validate, patch, execute).")
    print("No traceback parsing, no source edit, no sandbox restart.")


if __name__ == "__main__":
    main()
