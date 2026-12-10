#!/usr/bin/env python3
"""Run the eval set and write data/traces.json for the viewer."""
import json
import pathlib
import statistics
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from policy import execute           # noqa: E402
from scenarios import SCENARIOS      # noqa: E402

PRICE_PER_MTOK = 3.0                 # USD per million tokens, the assumption behind the cost column
ROOT = pathlib.Path(__file__).resolve().parent.parent


def summarise(runs):
    durations = [r["duration_ms"] for r in runs]
    tokens = sum(r["tokens"] for r in runs)
    passed = [r for r in runs if r["status"] == "passed"]
    failures = {}
    for run in runs:
        if run["failure"]:
            failures[run["failure"]] = failures.get(run["failure"], 0) + 1
    by_category = {}
    for run in runs:
        bucket = by_category.setdefault(run["category"], {"runs": 0, "passed": 0})
        bucket["runs"] += 1
        bucket["passed"] += 1 if run["status"] == "passed" else 0
    return {
        "runs": len(runs),
        "passed": len(passed),
        "pass_rate": round(100 * len(passed) / len(runs), 1),
        "p50_ms": round(statistics.median(durations), 3),
        "p95_ms": round(sorted(durations)[max(0, int(len(durations) * 0.95) - 1)], 3),
        "total_tokens": tokens,
        "cost_usd": round(tokens / 1_000_000 * PRICE_PER_MTOK, 4),
        "failures": failures,
        "by_category": by_category,
        "price_per_mtok_usd": PRICE_PER_MTOK,
    }


def main():
    runs = [execute(scenario) for scenario in SCENARIOS]
    payload = {
        "generated_by": "agent/run.py",
        "policy": "scripted policy (no model calls); traces are real executions of agent/policy.py",
        "token_note": "tokens are estimated at 4 characters per token, not measured",
        "latency_note": "each step waits for a seeded draw from agent/latency.py (model thinking, backend calls); the durations in the trace are real measurements of those waits, not of a hosted service",
        "summary": summarise(runs),
        "runs": runs,
    }
    out = ROOT / "data" / "traces.json"
    out.write_text(json.dumps(payload, indent=1))
    s = payload["summary"]
    print(f"{s['passed']}/{s['runs']} passed ({s['pass_rate']}%), p50 {s['p50_ms']}ms, "
          f"{s['total_tokens']} tokens, failures {s['failures']}")


if __name__ == "__main__":
    main()
