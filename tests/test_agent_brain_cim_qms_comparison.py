import unittest

from benchmarks.agent_brain_cim_qms_comparison import (
    ARMS, EPISODES, _cim_tool, _qms_tool, _score, run_trial, summarize,\n    summarize_monitor_readouts,
)


class _SequenceModel:
    def __init__(self, responses):
        self.responses = iter(responses)

    def __call__(self, messages):
        return next(self.responses)


class AgentBrainCimQmsComparisonTests(unittest.TestCase):
    def test_three_arms_are_defined(self):
        self.assertEqual(ARMS, ("baseline", "cim", "qms"))

    def test_episode_set_has_positive_and_negative_cases(self):
        self.assertEqual(set(EPISODES), {"normal", "sustained_cascade", "isolated_spike"})
        self.assertEqual(EPISODES["normal"]["expected"], "NORMAL")
        self.assertEqual(EPISODES["sustained_cascade"]["expected"], "ALERT")

    def test_machine_readable_grader_is_exact(self):
        self.assertTrue(_score('{"verdict":"ALERT"}', "ALERT"))
        self.assertFalse(_score("probably alert", "ALERT"))
        self.assertFalse(_score('{"verdict":"NORMAL"}', "ALERT"))

    def test_cim_tool_returns_recurrence_history(self):
        result = _cim_tool(EPISODES["sustained_cascade"]).handler({})
        self.assertEqual(len(result["history"]), 3)
        self.assertIn("score_p_l2", result["history"][-1])

    def test_qms_tool_returns_mithqal_readouts(self):
        result = _qms_tool(EPISODES["sustained_cascade"]).handler({})
        self.assertEqual(len(result["history"]), 3)
        self.assertIn("mithqal_memory", result["history"][-1])
        self.assertIn("score_pm", result["history"][-1])
        self.assertIn("score_max", result["history"][-1])

    def test_qms_readout_preserves_isolated_spike_signal(self):
        normal = _qms_tool(EPISODES["normal"]).handler({})
        spike = _qms_tool(EPISODES["isolated_spike"]).handler({})
        normal_peak = max(row["score_max"] for row in normal["history"])
        spike_peak = max(row["score_max"] for row in spike["history"])
        self.assertGreater(spike_peak, 4.0)
        self.assertLess(normal_peak, 0.1)

    def test_qms_arm_completes_agent_tool_loop_without_provider(self):
        model = _SequenceModel([
            '{"response":"","tool_call":{"name":"read_episode","arguments":{}}}',
            '{"response":"","tool_call":{"name":"qms_methqal_monitor","arguments":{}}}',
            '{"response":"{\\"verdict\\":\\"ALERT\\"}"}',
        ])
        result = run_trial(model, "qms", "sustained_cascade",
                           EPISODES["sustained_cascade"], 1)
        self.assertTrue(result["success"])
        self.assertTrue(result["monitor_invoked"])
        self.assertEqual(result["tool_calls"], 2)
        self.assertEqual(result["model_calls"], 3)

    def test_cim_arm_completes_agent_tool_loop_without_provider(self):
        model = _SequenceModel([
            '{"response":"","tool_call":{"name":"read_episode","arguments":{}}}',
            '{"response":"","tool_call":{"name":"cim_monitor","arguments":{}}}',
            '{"response":"{\\"verdict\\":\\"ALERT\\"}"}',
        ])
        result = run_trial(model, "cim", "sustained_cascade",
                           EPISODES["sustained_cascade"], 1)
        self.assertTrue(result["success"])
        self.assertTrue(result["monitor_invoked"])
        self.assertEqual(result["tool_calls"], 2)
        self.assertEqual(result["model_calls"], 3)

    def test_monitor_readouts_are_reported_separately_from_verdicts(self):
        qms = _qms_tool(EPISODES["isolated_spike"]).handler({})
        rows = [{
            "arm": "qms", "episode": "isolated_spike",
            "tool_events": [{
                "tool": "qms_methqal_monitor", "status": "success",
                "result": qms,
            }],
        }]
        summary = summarize_monitor_readouts(rows)
        self.assertGreater(summary["qms:isolated_spike"]["score_max"], 4.0)
        self.assertEqual(summary["qms:normal"], {})

    def test_summary_keeps_arms_separate(self):
        rows = [
            {"arm": "baseline", "success": True, "latency_seconds": 1.0,
             "model_calls": 1, "tool_calls": 1, "monitor_invoked": False},
            {"arm": "cim", "success": False, "latency_seconds": 2.0,
             "model_calls": 2, "tool_calls": 2, "monitor_invoked": True},
            {"arm": "qms", "success": True, "latency_seconds": 3.0,
             "model_calls": 2, "tool_calls": 2, "monitor_invoked": True},
        ]
        summary = summarize(rows)
        self.assertEqual(summary["baseline"]["accuracy"], 1.0)
        self.assertEqual(summary["cim"]["accuracy"], 0.0)
        self.assertEqual(summary["qms"]["monitor_invocations"], 1)


if __name__ == "__main__":
    unittest.main()
