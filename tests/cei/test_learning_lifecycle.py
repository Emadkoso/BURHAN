"""Evidence-gated CEI learning lifecycle and durable journal tests."""
import json
import tempfile
import unittest
from pathlib import Path

from burhan.tii import TIIEngine

from burhan.cei import (
    KnowledgeStateUnit, LearningUpdate, VerificationReport,
    LearningCycle, LearningLedger, evaluate_learning_update,
)


def make_update(update_id="u-1", target="k-new", evidence=("report:1",)):
    return LearningUpdate(
        update_id=update_id, target=target,
        change_summary="Record the measured result as scoped supporting evidence.",
        evidence_refs=evidence,
    )


def make_candidate(
    unit_id="k-new", value="42", *, provenance=("source:gemini-response",),
    supporting=("report:1",), contradicting=(), scope="integer-addition:17+25",
    revision_of=None,
):
    return KnowledgeStateUnit(
        unit_id=unit_id, subject="17+25", predicate="equals",
        object_value=value, epistemic_status="UNVERIFIED",
        observed_at="2026-12-25T12:00:00Z",
        provenance_refs=provenance,
        supporting_evidence=supporting,
        contradicting_evidence=contradicting,
        revision_of=revision_of, scope=scope,
    )


def make_verification(
    evidence=("report:1",), *, status="VERIFIED", success=True,
    verifier="test-verifier",
):
    return VerificationReport(
        task_id="task-1", status=status, success_criteria_met=success,
        evidence_refs=evidence, verifier_id=verifier,
    )


class LearningLifecycleTests(unittest.TestCase):
    def test_verified_execution_creates_supported_not_verified_knowledge(self):
        decision = evaluate_learning_update(
            make_update(), make_candidate(), make_verification(),
            evaluated_at="2026-12-25T12:01:00Z",
        )
        self.assertEqual(decision.status, "ACCEPTED")
        self.assertEqual(decision.knowledge_unit.epistemic_status, "SUPPORTED")
        self.assertNotEqual(decision.knowledge_unit.epistemic_status, "VERIFIED")

    def test_unverified_or_failed_execution_is_blocked(self):
        for report in (
            make_verification(status="INCONCLUSIVE", success=False),
            make_verification(status="VERIFIED", success=False),
            make_verification(verifier=None),
        ):
            decision = evaluate_learning_update(
                make_update(), make_candidate(), report,
            )
            self.assertEqual(decision.status, "BLOCKED")

    def test_missing_provenance_is_not_accepted(self):
        decision = evaluate_learning_update(
            make_update(), make_candidate(provenance=()), make_verification(),
        )
        self.assertEqual(decision.status, "INSUFFICIENT_EVIDENCE")

    def test_update_evidence_must_be_in_verification_and_candidate(self):
        update = make_update(evidence=("report:other",))
        decision = evaluate_learning_update(
            update, make_candidate(), make_verification(),
        )
        self.assertEqual(decision.status, "INSUFFICIENT_EVIDENCE")

    def test_contradicting_evidence_keeps_candidate_unknown(self):
        decision = evaluate_learning_update(
            make_update(),
            make_candidate(contradicting=("counterexample:1",)),
            make_verification(),
        )
        self.assertEqual(decision.status, "CONFLICTED")
        self.assertEqual(decision.knowledge_unit.epistemic_status, "UNKNOWN")

    def test_competing_same_scope_value_is_not_resolved_by_vote(self):
        prior = make_candidate(unit_id="k-prior", value="41")
        decision = evaluate_learning_update(
            make_update(), make_candidate(value="42"), make_verification(),
            existing_units=(prior,),
        )
        self.assertEqual(decision.status, "CONFLICTED")
        self.assertEqual(decision.knowledge_unit.epistemic_status, "UNKNOWN")
        self.assertIn("no automatic winner", decision.reason)

    def test_equivalent_scoped_knowledge_is_duplicate(self):
        prior = make_candidate(unit_id="k-prior", value="42")
        decision = evaluate_learning_update(
            make_update(), make_candidate(value="42"), make_verification(),
            existing_units=(prior,),
        )
        self.assertEqual(decision.status, "DUPLICATE")
        self.assertIsNone(decision.knowledge_unit)

    def test_revision_target_must_exist(self):
        decision = evaluate_learning_update(
            make_update(), make_candidate(revision_of="missing-unit"),
            make_verification(),
        )
        self.assertEqual(decision.status, "INSUFFICIENT_EVIDENCE")

    def test_revision_of_existing_knowledge_requires_explicit_adjudication(self):
        prior = make_candidate(unit_id="k-prior", value="41")
        decision = evaluate_learning_update(
            make_update(), make_candidate(value="42", revision_of="k-prior"),
            make_verification(), existing_units=(prior,),
        )
        self.assertEqual(decision.status, "CONFLICTED")
        self.assertEqual(decision.knowledge_unit.epistemic_status, "UNKNOWN")
        self.assertIn("explicit adjudication", decision.reason)

    def test_update_must_target_candidate_id(self):
        decision = evaluate_learning_update(
            make_update(target="wrong-id"), make_candidate(), make_verification(),
        )
        self.assertEqual(decision.status, "BLOCKED")

    def test_non_proposed_update_cannot_be_replayed_as_input(self):
        update = LearningUpdate(
            update_id="u-accepted", target="k-new", change_summary="already decided",
            evidence_refs=("report:1",), status="ACCEPTED",
        )
        decision = evaluate_learning_update(update, make_candidate(), make_verification())
        self.assertEqual(decision.status, "BLOCKED")


class LearningLedgerTests(unittest.TestCase):
    def test_learning_cycle_persists_and_reloads_accepted_knowledge(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "learning.json")
            ledger = LearningLedger(path)
            cycle = LearningCycle(ledger)
            decision = cycle.process(
                make_update(), make_candidate(), make_verification(),
                evaluated_at="2026-12-25T12:01:00Z",
            )
            self.assertEqual(decision.status, "ACCEPTED")
            restored = LearningLedger(path)
            self.assertEqual(len(restored.events), 1)
            self.assertEqual(len(restored.knowledge_units), 1)
            self.assertEqual(restored.knowledge_units[0].object_value, "42")
            self.assertEqual(restored.knowledge_units[0].epistemic_status, "SUPPORTED")

    def test_conflict_is_durable_and_produces_next_learning_target(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = LearningLedger(str(Path(directory) / "learning.json"))
            decision = ledger.review_and_append(
                make_update(), make_candidate(contradicting=("counter:1",)),
                make_verification(),
            )
            self.assertEqual(decision.status, "CONFLICTED")
            self.assertEqual(ledger.knowledge_units, ())
            self.assertEqual(len(ledger.unresolved_targets), 1)
            self.assertIn("UNKNOWN", ledger.unresolved_targets[0].action)

    def test_append_is_idempotent_for_same_update_and_payload(self):
        ledger = LearningLedger()
        decision = evaluate_learning_update(
            make_update(), make_candidate(), make_verification(),
        )
        first = ledger.append(decision)
        second = ledger.append(decision)
        self.assertEqual(first, second)
        self.assertEqual(len(ledger.events), 1)

    def test_same_update_id_with_changed_decision_is_rejected(self):
        ledger = LearningLedger()
        first = evaluate_learning_update(
            make_update(), make_candidate(), make_verification(),
        )
        ledger.append(first)
        changed = evaluate_learning_update(
            make_update(), make_candidate(value="43"), make_verification(),
        )
        with self.assertRaises(ValueError):
            ledger.append(changed)

    def test_returned_event_cannot_mutate_internal_journal(self):
        ledger = LearningLedger()
        decision = evaluate_learning_update(
            make_update(), make_candidate(), make_verification(),
        )
        event = ledger.append(decision)
        event["payload"]["reason"] = "caller mutation"
        self.assertNotEqual(ledger.events[0]["payload"]["reason"], "caller mutation")

    def test_hash_chain_detects_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "learning.json"
            ledger = LearningLedger(str(path))
            ledger.review_and_append(make_update(), make_candidate(), make_verification())
            document = json.loads(path.read_text(encoding="utf-8"))
            document["events"][0]["payload"]["reason"] = "tampered"
            path.write_text(json.dumps(document), encoding="utf-8")
            with self.assertRaises(ValueError):
                LearningLedger(str(path))

    def test_accepted_knowledge_projects_into_tii_and_survives_reload(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger_path = str(Path(directory) / "learning.json")
            tii_path = str(Path(directory) / "tii.json")
            ledger = LearningLedger(ledger_path)
            ledger.review_and_append(make_update(), make_candidate(), make_verification())
            engine = TIIEngine(ticks_per_game_day=24, persistence_path=tii_path)
            projected = ledger.project_to_tii(engine, save=True)
            self.assertEqual(projected, ("cei-knowledge:k-new",))
            self.assertEqual(
                engine.knowledge_nodes[projected[0]].properties["epistemic_status"],
                "SUPPORTED",
            )
            restored = TIIEngine(ticks_per_game_day=24, persistence_path=tii_path)
            self.assertIn(projected[0], restored.knowledge_nodes)
            self.assertEqual(
                restored.knowledge_nodes[projected[0]].properties["object_value"], "42"
            )

    def test_tii_projection_is_idempotent_and_refuses_collisions(self):
        ledger = LearningLedger()
        ledger.review_and_append(make_update(), make_candidate(), make_verification())
        engine = TIIEngine(ticks_per_game_day=24)
        first = ledger.project_to_tii(engine)
        event_count = len(engine.events)
        second = ledger.project_to_tii(engine)
        self.assertEqual(first, second)
        self.assertEqual(len(engine.events), event_count)

        other = TIIEngine(ticks_per_game_day=24)
        other.observe("cei-knowledge:k-new", {"foreign": "value"}, source="test")
        with self.assertRaises(ValueError):
            ledger.project_to_tii(other)

    def test_tii_projection_save_requires_configured_persistence(self):
        ledger = LearningLedger()
        ledger.review_and_append(make_update(), make_candidate(), make_verification())
        engine = TIIEngine(ticks_per_game_day=24)
        with self.assertRaises(ValueError):
            ledger.project_to_tii(engine, save=True)

    def test_ledger_is_append_only_and_bounded(self):
        ledger = LearningLedger()
        decision = evaluate_learning_update(
            make_update(), make_candidate(), make_verification(),
        )
        ledger.append(decision)
        with self.assertRaises(AttributeError):
            ledger.events.append({})
        self.assertEqual(len(ledger.events), 1)


if __name__ == "__main__":
    unittest.main()
