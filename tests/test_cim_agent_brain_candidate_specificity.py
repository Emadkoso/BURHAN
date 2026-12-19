import unittest

from benchmarks.cim_agent_brain_candidate_specificity import run_matrix


class CIMCandidateSpecificityTests(unittest.TestCase):
    def test_forward_cascade_passes_and_all_negative_controls_reject(self):
        report = run_matrix()
        self.assertTrue(report["positive_control_passed"])
        self.assertEqual(report["negative_control_count"], 4)
        self.assertEqual(report["negative_controls_passed"], 4)
        self.assertTrue(report["all_cases_passed"])

    def test_only_forward_cascade_reports_downstream_candidate(self):
        report = run_matrix()
        observed = {
            item["case"]: item["observed_downstream_candidate_ticks"]
            for item in report["results"]
        }
        self.assertEqual(observed["positive_forward_cascade"], [2])
        for name in (
            "no_edge", "reversed_edge", "independent_downstream_event",
            "self_decay_without_edges",
        ):
            self.assertEqual(observed[name], [])


if __name__ == "__main__":
    unittest.main()
