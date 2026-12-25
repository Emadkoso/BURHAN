"""Tests for the opt-in Warrant pre-decision runtime hook."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from burhan_warrant import ShadowAuditLog, WarrantShadowRuntime  # noqa: E402


class _RecordingKernel:
    def __init__(self, state: str = "VERIFIED", *, assessment_error: bool = False) -> None:
        self.state = state
        self.assessment_error = assessment_error
        self.calls: List[str] = []

    def assess_claim(self, claim_id: str) -> Dict[str, Any]:
        self.calls.append("assess_claim:" + claim_id)
        if self.assessment_error:
            raise RuntimeError("assessment unavailable")
        return {
            "claim_id": claim_id,
            "state": self.state,
            "independent_support_issuers": 1,
            "independent_contradict_issuers": 0,
            "has_verified_support": self.state == "VERIFIED",
            "has_verified_contradict": False,
        }

    def begin_decision(self, observation: Mapping[str, Any], *, source_id: str = "host") -> str:
        self.calls.append("begin_decision:" + source_id)
        return "decision-1"

    def record_evidence(self, *args: Any, **kwargs: Any) -> None:
        raise AssertionError("Warrant shadow hook must not record evidence")

    def complete_decision(self, *args: Any, **kwargs: Any) -> None:
        raise AssertionError("Warrant shadow hook must not complete decisions")


def _context(**extra: Any) -> Dict[str, Any]:
    result: Dict[str, Any] = {
        "claim_id": "CLM-RUNTIME",
        "evidence_records": [{
            "evidence_id": "EV-1",
            "issuer_entity_id": "issuer-1",
            "content_verified": True,
            "authenticated": True,
        }],
        "warrant_annotations": {
            "EV-1": {
                "supports_relation": "predictive",
                "scope": "cohort-A",
                "link_status": "explicit",
            }
        },
        "target_decision": {
            "target_relation": "predictive",
            "target_scope": "cohort-A",
        },
    }
    result.update(extra)
    return result


def test_hook_observes_assessment_before_forwarding_decision() -> None:
    kernel = _RecordingKernel()
    audit = ShadowAuditLog()
    runtime = WarrantShadowRuntime(kernel, audit_log=audit)

    decision_id = runtime.begin_decision(
        {"step": 1},
        source_id="runtime-test",
        warrant_context=_context(),
    )

    assert decision_id == "decision-1"
    assert kernel.calls == ["assess_claim:CLM-RUNTIME", "begin_decision:runtime-test"]
    assert len(audit.records) == 1
    assert runtime.last_shadow_record is audit.records[0]
    assert runtime.last_shadow_record.warrant_verdict == "JUSTIFIED"
    assert runtime.last_shadow_record.world_verified_promotion is False
    assert runtime.last_shadow_record.conflicts_preserved is True
    assert runtime.last_shadow_error is None


def test_supplied_cycle_snapshot_avoids_a_second_assessment() -> None:
    kernel = _RecordingKernel()
    runtime = WarrantShadowRuntime(kernel)

    context = _context(assessment_snapshot={
        "claim_id": "CLM-RUNTIME",
        "state": "CONTRADICTED",
        "independent_support_issuers": 1,
        "independent_contradict_issuers": 1,
        "has_verified_support": True,
        "has_verified_contradict": True,
    })
    decision_id = runtime.begin_decision({"step": 2}, warrant_context=context)

    assert decision_id == "decision-1"
    assert kernel.calls == ["begin_decision:host"]
    assert runtime.last_shadow_record is not None
    assert runtime.last_shadow_record.upstream_truth_status == "CONTESTED"
    assert runtime.last_shadow_record.warrant_verdict == "CONDITIONALLY_JUSTIFIED"


def test_mismatched_assessment_snapshot_fails_closed_without_blocking() -> None:
    kernel = _RecordingKernel()
    audit = ShadowAuditLog()
    runtime = WarrantShadowRuntime(kernel, audit_log=audit)

    context = _context(assessment_snapshot={
        "claim_id": "A-DIFFERENT-CLAIM",
        "state": "VERIFIED",
        "independent_support_issuers": 1,
        "independent_contradict_issuers": 0,
        "has_verified_support": True,
        "has_verified_contradict": False,
    })
    decision_id = runtime.begin_decision({"step": 22}, warrant_context=context)

    assert decision_id == "decision-1"
    assert kernel.calls == ["begin_decision:host"]
    assert len(audit.records) == 1
    assert audit.records[0].upstream_raw_status == "ERROR"
    assert audit.records[0].divergence_kind == "SCHEMA_ERROR_CAPTURED"


def test_assessment_failure_is_recorded_and_does_not_block_decision() -> None:
    kernel = _RecordingKernel(assessment_error=True)
    audit = ShadowAuditLog()
    runtime = WarrantShadowRuntime(kernel, audit_log=audit)

    decision_id = runtime.begin_decision({"step": 3}, warrant_context=_context())

    assert decision_id == "decision-1"
    assert kernel.calls == ["assess_claim:CLM-RUNTIME", "begin_decision:host"]
    assert len(audit.records) == 1
    assert audit.records[0].divergence_kind == "SCHEMA_ERROR_CAPTURED"
    assert runtime.last_shadow_error is None


def test_missing_context_fields_are_non_blocking() -> None:
    kernel = _RecordingKernel()
    runtime = WarrantShadowRuntime(kernel)

    decision_id = runtime.begin_decision(
        {"step": 4},
        warrant_context={"claim_id": "CLM-MISSING"},
    )

    assert decision_id == "decision-1"
    assert kernel.calls == ["begin_decision:host"]
    assert runtime.last_shadow_record is None
    assert runtime.last_shadow_error == "ValueError"


def test_monitor_is_opt_in_and_kernel_methods_are_delegated() -> None:
    kernel = _RecordingKernel()
    runtime = WarrantShadowRuntime(kernel)

    decision_id = runtime.begin_decision({"step": 5})
    assert decision_id == "decision-1"
    assert kernel.calls == ["begin_decision:host"]
    assert runtime.assess_claim("CLM-DELEGATED")["state"] == "VERIFIED"
    assert kernel.calls[-1] == "assess_claim:CLM-DELEGATED"
