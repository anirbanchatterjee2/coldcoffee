"""Conventional Python baseline for the purchase pipeline.

Comparison artifact only — the platform's primary representation is
``pipeline.json`` (IR). This file exists so the benchmark can measure an
honest like-for-like implementation.
"""


def run_pipeline(events, users, min_amount=50):
    if not events:
        raise ValueError("events is required and must be non-empty.")

    required = ("user_id", "kind", "amount")
    for i, event in enumerate(events):
        missing = [f for f in required if f not in event]
        if missing:
            raise ValueError(f"events[{i}] is missing required fields {missing}.")
        amount = event["amount"]
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            raise ValueError(
                f"events[{i}]['amount'] expected float, got {type(amount).__name__}: {amount!r}."
            )

    purchases = [e for e in events if e["kind"] == "purchase"]
    qualified = [e for e in purchases if e["amount"] >= min_amount]
    enriched = [{**e, **users.get(e["user_id"], {})} for e in qualified]

    def region_summary(items, region):
        filtered = [x for x in items if x.get("region") == region]
        return {"total": sum(x["amount"] for x in filtered), "count": len(filtered)}

    eu = region_summary(enriched, "EU")["total"]
    us = region_summary(enriched, "US")["total"]
    combined = eu + us
    tier = "gold" if combined >= 1000 else "standard"
    count = len(qualified)
    summary = (
        f"Processed {count} qualified purchases; "
        f"EU ${eu:.2f}, US ${us:.2f}; tier {tier}."
    )
    return {
        "summary": summary,
        "tier": tier,
        "eu_revenue": eu,
        "us_revenue": us,
        "qualified_count": count,
        "status": "completed",
    }
