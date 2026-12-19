import unittest

from burhan.cim_monitor import CIMPropagationMonitor
from burhan.universal_agent import UniversalAgentBrain
from research.cim.core import step as frozen_research_step


class CIMAgentBridgeTests(unittest.TestCase):
    def make_monitor(self, beta=0.40):
        return CIMPropagationMonitor(
            ["upstream", "downstream"],
            [[0.0, 0.0], [1.0, 0.0]],
            alpha=0.30, beta=beta, gamma=1.0, tau=0.01,
            local_threshold=0.25, signal_threshold=0.10,
        )

    def test_propagation_candidate_precedes_local_downstream_threshold(self):
        monitor = self.make_monitor()
        first = monitor.observe({"upstream": 1.0, "downstream": 0.0})
        second = monitor.observe({"upstream": 0.0, "downstream": 0.0})
        self.assertEqual(first["local_anomaly_components"], ["upstream"])
        self.assertEqual(second["local_anomaly_components"], [])
        self.assertIn("downstream", second["propagation_candidates"])
        self.assertGreater(abs(second["component_impacts"]["downstream"]), monitor.signal_threshold)
        self.assertLess(abs(second["local_deviations"]["downstream"]), monitor.local_threshold)

    def test_no_edge_means_no_downstream_propagation_signal(self):
        monitor = self.make_monitor(beta=0.0)
        monitor.observe({"upstream": 1.0, "downstream": 0.0})
        second = monitor.observe({"upstream": 0.0, "downstream": 0.0})
        self.assertNotIn("downstream", second["propagation_candidates"])
        self.assertAlmostEqual(second["component_impacts"]["downstream"], 0.0)


    def test_candidates_require_cross_component_influence_not_self_decay(self):
        monitor = self.make_monitor(beta=0.0)
        monitor.observe({"upstream": 1.0, "downstream": 0.0})
        result = monitor.observe({"upstream": 0.0, "downstream": 0.0})
        self.assertEqual(result["propagation_candidates"], [])
        self.assertGreater(result["component_impacts"]["upstream"], 0.0)
        self.assertEqual(result["propagated_impacts"]["upstream"], 0.0)
        self.assertEqual(result["propagated_impacts"]["downstream"], 0.0)

    def test_reversed_edge_does_not_report_downstream_candidate(self):
        monitor = CIMPropagationMonitor(
            ["upstream", "downstream"],
            [[0.0, 1.0], [0.0, 0.0]],
            alpha=0.30, beta=0.40, gamma=1.0, tau=0.01,
            local_threshold=0.25, signal_threshold=0.10,
        )
        monitor.observe({"upstream": 1.0, "downstream": 0.0})
        result = monitor.observe({"upstream": 0.0, "downstream": 0.0})
        self.assertNotIn("downstream", result["propagation_candidates"])
        self.assertAlmostEqual(result["propagated_impacts"]["downstream"], 0.0)

    def test_independent_downstream_impulse_is_not_mislabeled_as_propagation(self):
        monitor = self.make_monitor()
        monitor.observe({"upstream": 0.0, "downstream": 0.0})
        local_event = monitor.observe({"upstream": 0.0, "downstream": 1.0})
        self.assertEqual(local_event["local_anomaly_components"], ["downstream"])
        residual = monitor.observe({"upstream": 0.0, "downstream": 0.0})
        self.assertNotIn("downstream", residual["propagation_candidates"])
        self.assertAlmostEqual(residual["propagated_impacts"]["downstream"], 0.0)

    def test_bridge_update_matches_frozen_research_core(self):
        monitor = self.make_monitor()
        b = [1.0, 0.0]
        result = monitor.observe({"upstream": b[0], "downstream": b[1]})
        expected = frozen_research_step(
            [0.0, 0.0], monitor.w_tilde, b, [0.0, 0.0],
            alpha=monitor.alpha, beta=monitor.beta,
            gamma=monitor.gamma, threshold=monitor.tau,
        )
        self.assertAlmostEqual(result["component_impacts"]["upstream"], expected[0])
        self.assertAlmostEqual(result["component_impacts"]["downstream"], expected[1])

    def test_tool_registers_with_agent_brain_without_model_or_network(self):
        tool = self.make_monitor().as_agent_tool()
        brain = UniversalAgentBrain(
            model=lambda messages: '{"response":"offline test","tool_call":null}',
            tools=[tool], agent_id="cim-bridge-test",
        )
        self.assertIn("cim_propagation_monitor", brain.tools)
        result = brain.tools["cim_propagation_monitor"].handler({
            "deviations": {"upstream": 1.0, "downstream": 0.0}
        })
        self.assertEqual(result["tick"], 1)
        self.assertFalse(tool.requires_approval)

    def test_rejects_misaligned_or_non_finite_inputs(self):
        monitor = self.make_monitor()
        with self.assertRaises(ValueError):
            monitor.observe({"upstream": 1.0})
        with self.assertRaises(ValueError):
            monitor.observe({"upstream": float("nan"), "downstream": 0.0})

    def test_reset_starts_a_new_independent_episode(self):
        monitor = self.make_monitor()
        monitor.observe({"upstream": 1.0, "downstream": 0.0})
        result = monitor.observe({"upstream": 0.0, "downstream": 0.0}, reset=True)
        self.assertEqual(result["tick"], 1)
        self.assertNotIn("downstream", result["propagation_candidates"])


if __name__ == "__main__":
    unittest.main()
