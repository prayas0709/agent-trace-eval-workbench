# Flightdeck

**Live demo:** https://prayas0709.github.io/agent-trace-eval-workbench/ - static page, no login, reads the traces committed in `data/traces.json`.

A trace viewer and eval harness for tool-using agents: what the agent decided, which tools it called with which arguments, where the time and tokens went, and why a run failed.

> **Portfolio project.** The support tickets, the mock backend and the policy are all made up. Every trace in the repo is a real execution of `agent/policy.py`; nothing was hand-written to look good.

![Trace view](docs/img/trace.png)

A failing run, where the tool rejected the call and the harness names it:

![Failing run](docs/img/failure.png)

## The problem

When an agent gets a support ticket wrong, "it failed" is not an answer anyone can act on. Was it the wrong tool, a bad argument, a tool that errored, a loop, or a reply that went out without the fact the customer asked for? Those need different fixes, and only a trace plus a graded eval set tells them apart.

## What it does

- **Records every step.** Each run is a list of spans: a `plan` span (what the policy intends to do next, with its arguments) and a `tool` span (the call, its result, and whether it errored).
- **Grades the run on three checks.** The tool sequence has to match the expected sequence for that ticket, no tool call may error, and the customer reply has to contain the facts the ticket needed.
- **Groups the failures.** `tool_error`, `wrong_tool_sequence`, `incomplete_answer` and `step_limit`, each with a count, so a backlog of bad runs becomes a list of things to fix.
- **Accounts for cost.** Tokens per step (estimated at four characters per token) and a cost column at a stated per-million rate.
- **Views a trace end to end.** Waterfall with relative timing, click any span for its exact input and output JSON, and the tool sequence the agent chose next to the one it should have chosen.

## Results on the eval set

16 tickets across logistics, billing and account work.

| | |
| --- | --- |
| Pass rate | **10 / 16 (62.5%)** |
| By category | logistics 4/8 · billing 5/6 · account 1/2 |
| Failures | 3 tool errors · 1 wrong tool sequence · 1 step limit · 1 incomplete answer |
| Latency | p50 1.03s, p95 1.58s per run |
| Tokens and cost | 2,678 tokens, $0.008 at $3/M |

The 62.5% is the point, not a shortcoming to hide: each failure mode in the taxonomy is planted in exactly one scenario, so the harness is proven against known-bad runs. A harness that scores everything as passing is worthless.

## What is real and what is modelled

- **Real:** the tool implementations, their argument validation and error paths (`agent/mock_api.py`), the policy's decisions (`agent/policy.py`), the grading, and the traces.
- **Modelled:** there is no LLM. The policy walks a fixed plan per scenario, which is what makes the run reproducible without an API key. Latencies come from a seeded draw in `agent/latency.py` (a few hundred milliseconds of "thinking", tens of milliseconds of "backend") so the waterfall has realistic proportions; the durations recorded are real measurements of those waits. Token counts are estimated from text length.

Swapping the scripted policy for a real model means replacing `execute()` in `agent/policy.py` with a loop that asks the model for the next tool call. The trace format, the grading and the viewer do not change.

## Run it

```bash
python3 agent/run.py                  # re-run the eval set, rewrites data/traces.json (~15s)
python3 -m unittest discover -s tests # 7 tests
python3 -m http.server 8000           # then open http://localhost:8000
```

No dependencies outside the Python standard library, no build step for the viewer.

## Layout

```
agent/mock_api.py    the backend the tools read and write, with its error paths
agent/policy.py      the scripted agent: plan, call, record a span
agent/scenarios.py   the 16-ticket eval set, including the planted faults
agent/latency.py     the seeded latency model
agent/run.py         runs the set and writes data/traces.json
assets/app.js        the viewer: run list, waterfall, span detail, evals, failures
tests/test_policy.py proves the harness fails what it should fail
```

## Honest notes

- Grading tool sequences by exact equality is strict. A different but valid route to the same answer would be marked wrong; an LLM judge or a graph-based check would be fairer and is the obvious next step.
- Token counts are estimates, not tokenizer output, so the cost column is an order of magnitude rather than a bill.
- The eval set is 16 tickets. That is enough to show the harness works, not enough to say anything about a model's real-world reliability.
