"""A scripted policy that stands in for an LLM agent.

It has no model behind it: it walks a fixed plan of tool calls per scenario.
That is the point. It makes the traces, the token counts and the failures
reproducible, so the eval harness can be tested without an API key.
"""
import json
import time

from latency import model_step_ms, tool_ms
from mock_api import TOOLS, ToolError


def estimate_tokens(value) -> int:
    """Rough stand-in for a tokenizer: four characters per token."""
    text = value if isinstance(value, str) else json.dumps(value, default=str)
    return max(1, len(text) // 4)


class Run:
    def __init__(self, scenario):
        self.scenario = scenario
        self.steps = []
        self.started = time.perf_counter()
        self.tools_called = []
        self.errors = []
        self.final_answer = ""


def execute(scenario, plan=None, max_steps=None):
    """Run one scenario and return a trace record."""
    run = Run(scenario)
    plan = plan if plan is not None else scenario["plan"]
    limit = max_steps or scenario["max_steps"]
    run_started = run.started

    for index, (tool_name, args) in enumerate(plan):
        if index >= limit:
            run.errors.append("step_limit")
            break
        time.sleep(model_step_ms() / 1000)
        think_start = time.perf_counter()
        thought = {
            "intent": f"call {tool_name}",
            "args": args,
            "ticket": scenario["ticket"],
            "request": scenario["request"],
        }
        run.steps.append({
            "index": len(run.steps),
            "type": "plan",
            "name": f"plan -> {tool_name}",
            "start_ms": round((think_start - run_started) * 1000, 3),
            "duration_ms": round((time.perf_counter() - think_start) * 1000, 3),
            "tokens": estimate_tokens(thought),
            "input": {"request": scenario["request"], "context": "ticket + tool schema"},
            "output": thought,
            "ok": True,
        })

        time.sleep(tool_ms(tool_name) / 1000)
        tool_start = time.perf_counter()
        run.tools_called.append(tool_name)
        handler = TOOLS.get(tool_name)
        ok = True
        try:
            if handler is None:
                raise ToolError(f"unknown tool {tool_name}")
            result = handler(**args)
        except TypeError as exc:          # wrong arguments for the tool
            ok = False
            result = {"error": f"bad arguments: {exc}"}
            run.errors.append("bad_arguments")
        except ToolError as exc:
            ok = False
            result = {"error": str(exc)}
            run.errors.append("tool_error")
        run.steps.append({
            "index": len(run.steps),
            "type": "tool",
            "name": tool_name,
            "start_ms": round((tool_start - run_started) * 1000, 3),
            "duration_ms": round((time.perf_counter() - tool_start) * 1000, 3),
            "tokens": estimate_tokens(result),
            "input": args,
            "output": result,
            "ok": ok,
        })
        if tool_name == "draft_reply" and ok:
            run.final_answer = args.get("body", "")
        if tool_name == "escalate" and ok:
            run.final_answer = run.final_answer or args.get("reason", "")

    # Grade the run the way an eval harness would: tool choice, tool health,
    # and whether the customer-facing answer actually contains the facts.
    expected = scenario["expected_tools"]
    failure = None
    if "step_limit" in run.errors:
        failure = "step_limit"
    elif any(e in ("tool_error", "bad_arguments") for e in run.errors):
        failure = "tool_error"
    elif run.tools_called != expected:
        failure = "wrong_tool_sequence"
    else:
        missing = [fact for fact in scenario["required_facts"] if fact.lower() not in run.final_answer.lower()]
        if missing:
            failure = "incomplete_answer"

    duration = round((time.perf_counter() - run_started) * 1000, 3)
    tokens = sum(step["tokens"] for step in run.steps)
    return {
        "id": f"run-{scenario['id']}",
        "scenario": scenario["id"],
        "ticket": scenario["ticket"],
        "category": scenario["category"],
        "request": scenario["request"],
        "status": "failed" if failure else "passed",
        "failure": failure,
        "fault": scenario["fault"],
        "tools_called": run.tools_called,
        "expected_tools": expected,
        "required_facts": scenario["required_facts"],
        "missing_facts": [f for f in scenario["required_facts"] if f.lower() not in run.final_answer.lower()],
        "final_answer": run.final_answer,
        "start_ms": 0,
        "duration_ms": duration,
        "tokens": tokens,
        "steps": run.steps,
    }
