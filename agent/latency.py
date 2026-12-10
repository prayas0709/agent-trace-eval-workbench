"""A seeded latency model, not a measurement of any real service.

The policy itself runs in microseconds, which makes for a useless waterfall.
So each step waits for a seeded draw from a plausible distribution: a few
hundred milliseconds of "model thinking", tens of milliseconds of "backend
call". The durations recorded in the trace are real measurements of those
waits, and the viewer labels them as modelled.
"""
import random

_rng = random.Random(20261210)

TOOL_RANGES = {
    "search_orders": (18, 60),
    "get_order": (6, 18),
    "get_shipment": (8, 22),
    "carrier_status": (30, 120),
    "invoice_status": (10, 28),
    "issue_refund": (60, 180),
    "draft_reply": (20, 45),
    "escalate": (25, 70),
}


def model_step_ms() -> float:
    return round(_rng.uniform(180, 520), 1)


def tool_ms(name: str) -> float:
    low, high = TOOL_RANGES.get(name, (10, 40))
    return round(_rng.uniform(low, high), 1)
