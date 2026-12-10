"""The harness is only worth having if it fails the runs it should fail."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agent"))

from policy import execute            # noqa: E402
from scenarios import SCENARIOS       # noqa: E402
from run import summarise             # noqa: E402


class HarnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = {scenario["id"]: execute(scenario) for scenario in SCENARIOS}

    def test_every_scenario_produces_a_trace(self):
        self.assertEqual(len(self.runs), len(SCENARIOS))
        for run in self.runs.values():
            self.assertTrue(run["steps"], f"{run['scenario']} recorded no steps")
            self.assertTrue(run["tools_called"])

    def test_clean_scenarios_pass(self):
        for run in self.runs.values():
            if run["fault"] is None:
                self.assertEqual(run["status"], "passed", f"{run['scenario']} failed: {run['failure']}")

    def test_each_planted_fault_is_caught(self):
        expected = {
            "refund-too-large": "tool_error",
            "unknown-order": "tool_error",
            "bad-tracking": "tool_error",
            "escalate-without-checking": "wrong_tool_sequence",
            "retry-loop": "step_limit",
            "reply-missing-tracking": "incomplete_answer",
        }
        for scenario_id, reason in expected.items():
            run = self.runs[scenario_id]
            self.assertEqual(run["status"], "failed", f"{scenario_id} should have failed")
            self.assertEqual(run["failure"], reason, scenario_id)

    def test_tool_errors_are_marked_on_the_span(self):
        run = self.runs["unknown-order"]
        tool_spans = [s for s in run["steps"] if s["type"] == "tool"]
        self.assertFalse(tool_spans[-1]["ok"])
        self.assertIn("error", tool_spans[-1]["output"])

    def test_step_limit_stops_the_run(self):
        run = self.runs["retry-loop"]
        self.assertLessEqual(len(run["tools_called"]), 5)
        self.assertEqual(run["failure"], "step_limit")

    def test_missing_facts_are_reported(self):
        run = self.runs["reply-missing-tracking"]
        self.assertIn("BDX-99120", run["missing_facts"])

    def test_summary_math(self):
        runs = list(self.runs.values())
        summary = summarise(runs)
        self.assertEqual(summary["runs"], len(runs))
        self.assertEqual(summary["passed"], sum(1 for r in runs if r["status"] == "passed"))
        self.assertAlmostEqual(summary["pass_rate"], round(100 * summary["passed"] / summary["runs"], 1))
        self.assertEqual(sum(summary["by_category"][c]["runs"] for c in summary["by_category"]), len(runs))
        self.assertLessEqual(summary["p50_ms"], summary["p95_ms"])


if __name__ == "__main__":
    unittest.main()
