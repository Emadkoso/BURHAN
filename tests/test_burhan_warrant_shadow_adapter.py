"""Unit tests for the hardened read-only BURHAN Shadow Mode Adapter (Covenant ABI v1)."""

from __future__ import annotations

import json
import sys
import tempfile
import time
import unittest
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from burhan_warrant import (  # noqa: E402
    ADAPTER_MODE,
    ShadowAuditLog,
    evaluate_warrant,
    map_al_mizan_decision,
    map_burhan_state,
    map_covenant_status,
    shadow_observe_al_mizan,
    shadow_observe_burhan_kernel,
    shadow_observe_evidence_bundle,
)


class _EvidenceDecision(str, Enum):
    ACCEPT = "accept"
    ABSTAIN = "abstain"
    CONFLICT = "conflict"


@dataclass(frozen=True)
class _EvidenceItem:
    evidence_id: str
    source: str
    quote: str
    confidence: float
    verified: bool
    superseded: bool = False
    claim: str = ""
    stance: str = "unknown"


@dataclass(frozen=True)
class _EvidenceAssessment:
    decision: _EvidenceDecision
    selected: Optional[_EvidenceItem]
    eligible_count: int
    rejected_count: int
    reason: str


@dataclass(frozen=True)
class _Evidence:
    observation: Mapping[str, Any]
    interpretation: str = ""


@dataclass(frozen=True)
class _EvidenceBundle:
    evidence: Tuple[_Evidence, ...]
    domain: str
    adapter_id: str


class _MockBurhanKernel:
    def __init__(self, state: str) -> None:
        self._state = state
        self.calls: List[str] = []

    def assess_claim(self, claim_id: str) -> Dict[str, Any]:
        self.calls.append(f"assess_claim:{claim_id}")
        return {
            "claim_id": claim_id,
            "state": self._state,
            "independent_support_issuers": 1 if self._state in ("VERIFIED", "SUPPORTED", "CONTRADICTED") else 0,
            "independent_contradict_issuers": 1 if self._state == "CONTRADICTED" else 0,
            "has_verified_support": self._state == "VERIFIED",
            "has_verified_contradict": self._state == "CONTRADICTED",
        }

    def begin_decision(self, *args: Any, **kwargs: Any) -> str:
        raise AssertionError("Shadow Mode must NEVER call begin_decision")

    def complete_decision(self, *args: Any, **kwargs: Any) -> None:
        raise AssertionError("Shadow Mode must NEVER call complete_decision")

    def record_evidence(self, *args: Any, **kwargs: Any) -> Dict[str, Any]:
        raise AssertionError("Shadow Mode must NEVER call record_evidence")


class _ExplodingBurhanKernel:
    def assess_claim(self, claim_id: str) -> Dict[str, Any]:
        raise RuntimeError(f"upstream kernel boom for {claim_id}")


class TestBurhanShadowAdapter(unittest.TestCase):
    def test_status_mappings_are_fail_closed(self) -> None:
        self.assertEqual(map_burhan_state("VERIFIED"), "OK")
        self.assertEqual(map_burhan_state("CONTRADICTED"), "CONTESTED")
        self.assertEqual(map_burhan_state("SUPERSEDED"), "UNKNOWN")
        self.assertEqual(map_burhan_state("SOMETHING_NEW"), "UNKNOWN")
        self.assertEqual(map_al_mizan_decision(_EvidenceDecision.ACCEPT), "OK")
        self.assertEqual(map_al_mizan_decision(_EvidenceDecision.CONFLICT), "CONTESTED")
        self.assertEqual(map_al_mizan_decision(_EvidenceDecision.ABSTAIN), "UNKNOWN")
        self.assertEqual(map_covenant_status("PASS"), "OK")
        self.assertEqual(map_covenant_status("CONFLICT"), "CONTESTED")
        self.assertEqual(map_covenant_status("UNRECOGNIZED"), "UNKNOWN")

    def test_fault_isolation_when_assess_claim_raises(self) -> None:
        rec = shadow_observe_burhan_kernel(
            kernel=_ExplodingBurhanKernel(),
            claim_id="CLM-BOOM",
            evidence_records=[],
            target_decision={"target_relation": "interventional", "target_scope": "human"},
        )
        self.assertEqual(rec.adapter_mode, ADAPTER_MODE)
        self.assertIsNone(rec.warrant_verdict)
        self.assertEqual(rec.divergence_kind, "SCHEMA_ERROR_CAPTURED")
        self.assertFalse(rec.conflicts_preserved)
        self.assertFalse(rec.world_verified_promotion)
        self.assertIn("RuntimeError", rec.error_message or "")

    def test_unknown_or_missing_link_status_fails_closed_to_ambiguous(self) -> None:
        kernel = _MockBurhanKernel("VERIFIED")
        for bad_link in (None, "unknown_status", "inferred", ""):
            annotation: Dict[str, Any] = {"supports_relation": "interventional", "scope": "human_clinical"}
            if bad_link is not None:
                annotation["link_status"] = bad_link
            rec = shadow_observe_burhan_kernel(
                kernel=kernel,
                claim_id="CLM-LINK",
                evidence_records=[{
                    "evidence_id": "EV-1",
                    "issuer_entity_id": "lab_alpha",
                    "content_verified": True,
                    "authenticated": True,
                }],
                warrant_annotations={"EV-1": annotation},
                target_decision={"target_relation": "interventional", "target_scope": "human_clinical"},
            )
            self.assertEqual(rec.warrant_verdict, "UNDERDETERMINED")
            self.assertEqual(rec.warrant_location, "ambiguous_premise_links")
            self.assertEqual(rec.divergence_kind, "OVER_PERMISSIVE_UPSTREAM")

    def test_deterministic_replay_hash_ignores_timestamp(self) -> None:
        kernel = _MockBurhanKernel("VERIFIED")
        kwargs = dict(
            kernel=kernel,
            claim_id="CLM-REPLAY",
            request_id="req-fixed-replay",
            evidence_records=[{
                "evidence_id": "EV-R",
                "issuer_entity_id": "org_1",
                "content_verified": True,
                "authenticated": True,
            }],
            warrant_annotations={
                "EV-R": {
                    "supports_relation": "interventional",
                    "scope": "human_clinical",
                    "link_status": "explicit",
                }
            },
            target_decision={"target_relation": "interventional", "target_scope": "human_clinical"},
        )
        first = shadow_observe_burhan_kernel(**kwargs)
        time.sleep(0.01)
        second = shadow_observe_burhan_kernel(**kwargs)
        self.assertNotEqual(first.timestamp_unix, second.timestamp_unix)
        self.assertEqual(first.record_sha256, second.record_sha256)

    def test_unannotated_kernel_evidence_stays_underdetermined(self) -> None:
        kernel = _MockBurhanKernel("VERIFIED")
        rec = shadow_observe_burhan_kernel(
            kernel=kernel,
            claim_id="CLM-1",
            evidence_records=[{
                "evidence_id": "EV-1",
                "issuer_entity_id": "lab_alpha",
                "content_verified": True,
                "authenticated": True,
            }],
            target_decision={
                "target_relation": "interventional",
                "target_scope": "human_clinical",
                "error_cost": 0.9,
            },
        )
        self.assertEqual(rec.warrant_verdict, "UNDERDETERMINED")
        self.assertEqual(rec.divergence_kind, "OVER_PERMISSIVE_UPSTREAM")
        self.assertTrue(rec.conflicts_preserved)
        self.assertEqual(kernel.calls, ["assess_claim:CLM-1"])

    def test_annotated_kernel_scope_mismatch_and_no_stitching(self) -> None:
        kernel = _MockBurhanKernel("VERIFIED")
        rec = shadow_observe_burhan_kernel(
            kernel=kernel,
            claim_id="CLM-STITCH",
            evidence_records=[
                {"evidence_id": "P1", "issuer_entity_id": "s1", "content_verified": True, "authenticated": True},
                {"evidence_id": "P2", "issuer_entity_id": "s2", "content_verified": True, "authenticated": True},
            ],
            warrant_annotations={
                "P1": {"supports_relation": "interventional", "scope": "scope_A", "link_status": "explicit"},
                "P2": {"supports_relation": "predictive", "scope": "scope_B", "link_status": "explicit"},
            },
            target_decision={"target_relation": "interventional", "target_scope": "scope_B", "error_cost": 0.8},
        )
        self.assertEqual(rec.warrant_verdict, "INSUFFICIENT_WARRANT")
        self.assertEqual(rec.warrant_location, "scope_mismatch")

    def test_contested_kernel_state_preserved(self) -> None:
        kernel = _MockBurhanKernel("CONTRADICTED")
        rec = shadow_observe_burhan_kernel(
            kernel=kernel,
            claim_id="CLM-CONFLICT",
            evidence_records=[{
                "evidence_id": "P1",
                "issuer_entity_id": "s1",
                "content_verified": True,
                "authenticated": True,
            }],
            warrant_annotations={
                "P1": {"supports_relation": "interventional", "scope": "scope_A", "link_status": "explicit"}
            },
            target_decision={"target_relation": "interventional", "target_scope": "scope_A", "error_cost": 0.5},
        )
        self.assertEqual(rec.upstream_truth_status, "CONTESTED")
        self.assertTrue(rec.conflicts_preserved)
        self.assertFalse(rec.world_verified_promotion)
        self.assertEqual(rec.divergence_kind, "UPSTREAM_CONTESTED_OR_UNKNOWN")

    def test_al_mizan_bridge_verified_vs_unverified(self) -> None:
        evidence_item = _EvidenceItem(
            evidence_id="EV-1",
            source="journal_x",
            quote="effect observed in mice",
            confidence=0.95,
            verified=True,
        )
        assessment = _EvidenceAssessment(
            decision=_EvidenceDecision.ACCEPT,
            selected=evidence_item,
            eligible_count=1,
            rejected_count=0,
            reason="ok",
        )
        rec_cond = shadow_observe_al_mizan(
            assessment=assessment,
            evidence_items=[evidence_item],
            warrant_annotations={
                "EV-1": {"supports_relation": "interventional", "scope": "mice", "link_status": "explicit"}
            },
            target_decision={
                "target_relation": "interventional",
                "target_scope": "human",
                "assumptions": [{
                    "assumption_id": "A1",
                    "premise_id": "EV-1",
                    "bridges_relation": "interventional",
                    "bridges_scope": "human",
                    "status": "UNVERIFIED_ASSUMED",
                    "source_verified": False,
                }],
            },
            available_tests=[{"test_id": "T_BRIDGE", "action": "verify_bridging_assumption"}],
        )
        self.assertEqual(rec_cond.warrant_verdict, "CONDITIONALLY_JUSTIFIED")
        self.assertEqual(rec_cond.missing_evidence_test_id, "T_BRIDGE")

        rec_ok = shadow_observe_al_mizan(
            assessment=assessment,
            evidence_items=[evidence_item],
            warrant_annotations={
                "EV-1": {"supports_relation": "interventional", "scope": "mice", "link_status": "explicit"}
            },
            target_decision={
                "target_relation": "interventional",
                "target_scope": "human",
                "assumptions": [{
                    "assumption_id": "A1",
                    "premise_id": "EV-1",
                    "bridges_relation": "interventional",
                    "bridges_scope": "human",
                    "status": "VERIFIED",
                    "source_verified": True,
                    "evidence_ref": "REG-1",
                }],
            },
            evidence_registry=[{
                "evidence_id": "REG-1",
                "premise_id": "EV-1",
                "assumption_id": "A1",
                "verified": True,
                "source_id": "bridging_rct_2026",
                "evidence_span": "human cohort confirmed equivalence",
            }],
        )
        self.assertEqual(rec_ok.warrant_verdict, "JUSTIFIED")
        self.assertEqual(rec_ok.resolved_evidence_ids, ["REG-1"])
        self.assertFalse(rec_ok.divergence_detected)

    def test_evidence_bundle_and_audit_log_export(self) -> None:
        audit_log = ShadowAuditLog()
        bundle = _EvidenceBundle(
            evidence=(
                _Evidence(
                    observation={"observation_id": "OBS-1", "source_id": "sensor_a", "verified": True},
                    interpretation="correlation observed",
                ),
            ),
            domain="medical",
            adapter_id="adapter_test",
        )
        rec = shadow_observe_evidence_bundle(
            bundle=bundle,
            covenant_status="PASS",
            warrant_annotations={
                "OBS-1": {"supports_relation": "predictive", "scope": "cohort_x", "link_status": "explicit"}
            },
            target_decision={"target_relation": "interventional", "target_scope": "cohort_x"},
            audit_log=audit_log,
        )
        self.assertEqual(rec.warrant_verdict, "INSUFFICIENT_WARRANT")
        self.assertTrue(rec.conflicts_preserved)

        error_record = shadow_observe_evidence_bundle(
            bundle=bundle,
            covenant_status="PASS",
            target_decision={"target_relation": "INVALID_REL", "target_scope": "cohort_x"},
            audit_log=audit_log,
        )
        self.assertEqual(error_record.divergence_kind, "SCHEMA_ERROR_CAPTURED")
        self.assertFalse(error_record.conflicts_preserved)

        summary = audit_log.summary()
        self.assertEqual(summary["total"], 2)
        self.assertEqual(summary["divergences"], 2)
        self.assertTrue(summary["all_world_verified_false"])
        self.assertFalse(summary["all_conflicts_preserved"])

        with tempfile.TemporaryDirectory() as tmp:
            output = audit_log.export_jsonl(Path(tmp) / "shadow.jsonl")
            lines = output.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[0])["record_sha256"], rec.record_sha256)


class TestWarrantUpstreamTruthGate(unittest.TestCase):
    @staticmethod
    def _direct_request(upstream_status: str) -> Dict[str, Any]:
        return {
            "schema_version": "warrant.v1",
            "request_id": f"upstream-gate-{upstream_status.lower()}",
            "upstream_truth_status": upstream_status,
            "premises": [{
                "premise_id": "P1",
                "source_id": "SRC-1",
                "verified": True,
                "supports_relation": "predictive",
                "scope": "human_clinical",
                "link_status": "explicit",
            }],
            "decision": {
                "target_relation": "predictive",
                "target_scope": "human_clinical",
            },
        }

    def test_contested_and_unknown_upstream_cannot_yield_justified(self) -> None:
        for upstream_status in ("CONTESTED", "UNKNOWN"):
            with self.subTest(upstream_status=upstream_status):
                response = evaluate_warrant(self._direct_request(upstream_status))
                self.assertEqual(response["verdict"], "CONDITIONALLY_JUSTIFIED")
                self.assertEqual(response["warrant_location"], "upstream_truth_status_not_ok")
                self.assertEqual(
                    response["validity_bounds"]["upstream_truth_status"],
                    upstream_status,
                )
                self.assertTrue(response["validity_bounds"]["conflicts_preserved"])
                self.assertFalse(response["validity_bounds"]["world_verified_promotion"])

    def test_ok_upstream_retains_justified_result(self) -> None:
        response = evaluate_warrant(self._direct_request("OK"))
        self.assertEqual(response["verdict"], "JUSTIFIED")
        self.assertEqual(response["warrant_location"], "none")

    def test_verified_bridge_does_not_override_unknown_upstream(self) -> None:
        request = self._direct_request("UNKNOWN")
        request["premises"][0]["scope"] = "animal_model"
        request["decision"].update({
            "target_scope": "human_clinical",
            "assumptions": [{
                "assumption_id": "A1",
                "premise_id": "P1",
                "bridges_relation": "predictive",
                "bridges_scope": "human_clinical",
                "status": "VERIFIED",
                "source_verified": True,
                "evidence_ref": "REG-1",
            }],
        })
        request["evidence_registry"] = [{
            "evidence_id": "REG-1",
            "premise_id": "P1",
            "assumption_id": "A1",
            "verified": True,
            "source_id": "SRC-BRIDGE",
            "evidence_span": "validated bridge evidence",
        }]
        response = evaluate_warrant(request)
        self.assertEqual(response["verdict"], "CONDITIONALLY_JUSTIFIED")
        self.assertEqual(response["warrant_location"], "upstream_truth_status_not_ok")
        self.assertEqual(response["resolved_evidence_ids"], ["REG-1"])
        self.assertEqual(response["validity_bounds"]["upstream_truth_status"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
