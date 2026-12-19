import unittest
from burhan.qms_methqal_monitor import QMSMethqalMonitor
from burhan.universal_agent import UniversalAgentBrain

class QMSMethqalMonitorTests(unittest.TestCase):
    def make_monitor(self, **kwargs):
        return QMSMethqalMonitor(["a", "b"], [[0.0, 0.0], [1.0, 0.0]], **kwargs)

    def test_first_step_matches_equation_and_readouts(self):
        result = self.make_monitor().observe({"a": 2.0, "b": 0.0})
        self.assertAlmostEqual(result["p_state"]["a"], 1.0)
        self.assertAlmostEqual(result["mithqal_memory"]["a"], 0.03)
        self.assertAlmostEqual(result["score_p_l2"], 1.0)
        self.assertAlmostEqual(result["score_pm"], 1.03)
        self.assertAlmostEqual(result["score_max"], 4.03)

    def test_mithqal_uses_new_p_in_update(self):
        monitor = self.make_monitor(eta=0.5)
        first = monitor.observe({"a": 2.0, "b": 0.0})
        second = monitor.observe({"a": 0.0, "b": 0.0})
        self.assertAlmostEqual(first["mithqal_memory"]["a"], 0.5)
        self.assertAlmostEqual(second["p_state"]["a"], 0.7)
        self.assertAlmostEqual(second["p_state"]["b"], 0.25)
        self.assertAlmostEqual(second["mithqal_memory"]["a"], 0.6)
        self.assertAlmostEqual(second["mithqal_memory"]["b"], 0.125)

    def test_no_edge_prevents_cross_component_propagation(self):
        monitor = QMSMethqalMonitor(["a", "b"], [[0, 0], [0, 0]], eta=0.5)
        monitor.observe({"a": 2.0, "b": 0.0})
        result = monitor.observe({"a": 0.0, "b": 0.0})
        self.assertEqual(result["p_state"]["b"], 0.0)
        self.assertEqual(result["mithqal_memory"]["b"], 0.0)

    def test_zero_input_stays_zero(self):
        result = self.make_monitor().observe({"a": 0.0, "b": 0.0})
        self.assertEqual(result["score_p_l2"], 0.0)
        self.assertEqual(result["score_pm"], 0.0)
        self.assertEqual(result["score_max"], 0.0)

    def test_reset_isolates_independent_episodes(self):
        monitor = self.make_monitor()
        monitor.observe({"a": 2.0, "b": 0.0})
        result = monitor.observe({"a": 0.0, "b": 0.0}, reset=True)
        self.assertEqual(result["tick"], 1)
        self.assertEqual(result["p_state"], {"a": 0.0, "b": 0.0})
        self.assertEqual(result["mithqal_memory"], {"a": 0.0, "b": 0.0})

    def test_external_input_is_additive(self):
        result = self.make_monitor().observe({"a": 0.0, "b": 0.0}, external={"a": 1.25, "b": 0.0})
        self.assertAlmostEqual(result["p_state"]["a"], 1.25)

    def test_rejects_invalid_inputs_and_parameters(self):
        monitor = self.make_monitor()
        with self.assertRaises(ValueError): monitor.observe({"a": 1.0})
        with self.assertRaises(ValueError): monitor.observe({"a": float("nan"), "b": 0.0})
        with self.assertRaises(ValueError): self.make_monitor(eta=1.0)
        with self.assertRaises(ValueError): self.make_monitor(alpha=0.8, beta=0.3)

    def test_tool_is_registered_read_only_in_agent_brain(self):
        tool = self.make_monitor().as_agent_tool()
        brain = UniversalAgentBrain(model=lambda messages: '{"response":"ok","tool_call":null}', tools=[tool], agent_id="qms-methqal-test")
        self.assertIn("qms_methqal_monitor", brain.tools)
        self.assertFalse(tool.requires_approval)
        result = brain.tools["qms_methqal_monitor"].handler({"deviations": {"a": 2.0, "b": 0.0}})
        self.assertEqual(result["tick"], 1)
        self.assertIn("score_pm", result)
        self.assertIn("score_max", result)

if __name__ == "__main__":
    unittest.main()