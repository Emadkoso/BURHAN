"""Standard-library tests for CEI data contracts."""
import unittest

from burhan.cei import (
    ExecutionEvidence, ExperimentPlan, Hypothesis, KnowledgeStateUnit,
    LearningUpdate, Prediction, ProblemSpec, VerificationReport,
)


class ContractTests(unittest.TestCase):
    def test_problem_spec_requires_objective_and_known_risk(self):
        with self.assertRaises(ValueError):
            ProblemSpec(task_id="t1", objective=" ")
        with self.assertRaises(ValueError):
            ProblemSpec(task_id="t1", objective="diagnose", risk_level="unknown")

    def test_verified_knowledge_requires_provenance_and_support(self):
        with self.assertRaises(ValueError):
            KnowledgeStateUnit(
                unit_id="k1", subject="service", predicate="status",
                object_value="down", epistemic_status="VERIFIED",
            )
        item = KnowledgeStateUnit(
            unit_id="k2", subject="service", predicate="status",
            object_value="down", epistemic_status="VERIFIED",
            provenance_refs=("log:1",), supporting_evidence=("test:1",),
        )
        self.assertEqual(item.epistemic_status, "VERIFIED")

    def test_prediction_probability_is_bounded(self):
        with self.assertRaises(ValueError):
            Prediction("p1", "h1", "service returns 503", probability=1.2)

    def test_execution_cannot_claim_unexecuted_action_verified(self):
        with self.assertRaises(ValueError):
            ExecutionEvidence(
                task_id="t1", action="deploy", status="BLOCKED",
                verification_status="VERIFIED",
            )

    def test_verified_execution_requires_output_reference(self):
        with self.assertRaises(ValueError):
            ExecutionEvidence(
                task_id="t1", action="run-test", status="EXECUTED",
                verification_status="VERIFIED",
            )

    def test_verified_report_requires_evidence(self):
        with self.assertRaises(ValueError):
            VerificationReport(
                task_id="t1", status="VERIFIED", success_criteria_met=True,
            )

    def test_accepted_learning_update_requires_evidence(self):
        with self.assertRaises(ValueError):
            LearningUpdate(
                update_id="u1", target="strategy", change_summary="change",
                status="ACCEPTED",
            )

    def test_hypothesis_and_experiment_contracts(self):
        h = Hypothesis("h1", "cache causes stale reads")
        e = ExperimentPlan("e1", "compare cache on and off", risk_level="low")
        self.assertEqual(h.status, "PROPOSED")
        self.assertTrue(e.requires_approval)


if __name__ == "__main__":
    unittest.main()
