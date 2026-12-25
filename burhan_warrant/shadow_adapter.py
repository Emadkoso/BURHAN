"""Read-only Shadow Mode Adapter connecting live BURHAN interfaces to Warrant Engine v1.

Matches the live BURHAN interface shapes supplied for this integration:
    - BurhanKernel.assess_claim(claim_id) -> Dict[str, Any]
    - AlMizan EvidenceAssessment / EvidenceItem
    - truth.types Evidence(observation, interpretation) / EvidenceBundle

This module does not mutate BURHAN state, invoke decision lifecycle methods,
block decisions, or promote evidence to world-verified status.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Union

from .engine import SCHEMA_VERSION, evaluate_warrant

ADAPTER_MODE = "SHADOW_READ_ONLY"

_BURHAN_STATE_TO_UPSTREAM: Mapping[str, str] = {
    "VERIFIED": "OK",
    "SUPPORTED": "OK",
    "CONTRADICTED": "CONTESTED",
    "UNKNOWN": "UNKNOWN",
    "UNVERIFIED": "UNKNOWN",
    "METADATA_ELIGIBLE": "UNKNOWN",
    "SUPERSEDED": "UNKNOWN",
}
_AL_MIZAN_DECISION_TO_UPSTREAM: Mapping[str, str] = {
    "accept": "OK",
    "conflict": "CONTESTED",
    "abstain": "UNKNOWN",
}
_COVENANT_STATUS_TO_UPSTREAM: Mapping[str, str] = {
    "PASS": "OK",
    "VERIFIED": "OK",
    "OK": "OK",
    "CONTESTED": "CONTESTED",
    "CONFLICT": "CONTESTED",
    "UNKNOWN": "UNKNOWN",
    "ABSTAIN": "UNKNOWN",
    "INSUFFICIENT": "UNKNOWN",
}


def _sha256_json(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def _enum_value(val: Any) -> str:
    if hasattr(val, "value"):
        return str(val.value)
    return str(val)


def map_burhan_state(state: Any) -> str:
    return _BURHAN_STATE_TO_UPSTREAM.get(_enum_value(state).upper(), "UNKNOWN")


def map_al_mizan_decision(decision: Any) -> str:
    return _AL_MIZAN_DECISION_TO_UPSTREAM.get(_enum_value(decision).lower(), "UNKNOWN")


def map_covenant_status(status: Any) -> str:
    return _COVENANT_STATUS_TO_UPSTREAM.get(_enum_value(status).upper(), "UNKNOWN")


def _classify_divergence(upstream_status: str, verdict: Optional[str], had_error: bool) -> tuple[bool, str]:
    if had_error:
        return True, "SCHEMA_ERROR_CAPTURED"
    if upstream_status in ("CONTESTED", "UNKNOWN"):
        return (verdict == "JUSTIFIED"), "UPSTREAM_CONTESTED_OR_UNKNOWN"
    if upstream_status == "OK" and verdict != "JUSTIFIED":
        return True, "OVER_PERMISSIVE_UPSTREAM"
    return False, "NONE"


def _verify_conflicts_preserved(upstream_truth_status: str, resp: Optional[Dict[str, Any]]) -> bool:
    """Verify echoed upstream status and non-promotion in the engine's sealed response."""
    if not isinstance(resp, dict):
        return False
    bounds = resp.get("validity_bounds")
    if not isinstance(bounds, dict):
        return False
    return (
        bounds.get("upstream_truth_status") == upstream_truth_status
        and bounds.get("conflicts_preserved") is True
        and bounds.get("world_verified_promotion") is False
    )


@dataclass(frozen=True)
class ShadowWarrantRecord:
    request_id: str
    adapter_source: str
    adapter_mode: str
    timestamp_unix: float
    upstream_raw_status: str
    upstream_truth_status: str
    warrant_verdict: Optional[str]
    warrant_location: Optional[str]
    missing_evidence_test_id: Optional[str]
    resolved_evidence_ids: List[str]
    divergence_detected: bool
    divergence_kind: str
    world_verified_promotion: bool
    conflicts_preserved: bool
    error_message: Optional[str]
    warrant_response: Optional[Dict[str, Any]]
    record_sha256: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "request_id": self.request_id,
            "adapter_source": self.adapter_source,
            "adapter_mode": self.adapter_mode,
            "timestamp_unix": self.timestamp_unix,
            "upstream_raw_status": self.upstream_raw_status,
            "upstream_truth_status": self.upstream_truth_status,
            "warrant_verdict": self.warrant_verdict,
            "warrant_location": self.warrant_location,
            "missing_evidence_test_id": self.missing_evidence_test_id,
            "resolved_evidence_ids": list(self.resolved_evidence_ids),
            "divergence_detected": self.divergence_detected,
            "divergence_kind": self.divergence_kind,
            "world_verified_promotion": self.world_verified_promotion,
            "conflicts_preserved": self.conflicts_preserved,
            "error_message": self.error_message,
            "warrant_response": self.warrant_response,
            "record_sha256": self.record_sha256,
        }


class ShadowAuditLog:
    """Append-only in-memory Shadow Mode audit log with JSONL export."""

    def __init__(self) -> None:
        self._records: List[ShadowWarrantRecord] = []

    def append(self, record: ShadowWarrantRecord) -> None:
        self._records.append(record)

    @property
    def records(self) -> List[ShadowWarrantRecord]:
        return list(self._records)

    def summary(self) -> Dict[str, Any]:
        by_verdict: Dict[str, int] = {}
        by_divergence: Dict[str, int] = {}
        divergences = 0
        for record in self._records:
            verdict_key = record.warrant_verdict if record.warrant_verdict is not None else "ERROR"
            by_verdict[verdict_key] = by_verdict.get(verdict_key, 0) + 1
            by_divergence[record.divergence_kind] = by_divergence.get(record.divergence_kind, 0) + 1
            if record.divergence_detected:
                divergences += 1
        return {
            "total": len(self._records),
            "divergences": divergences,
            "by_verdict": by_verdict,
            "by_divergence_kind": by_divergence,
            "all_world_verified_false": all(not record.world_verified_promotion for record in self._records),
            "all_conflicts_preserved": all(record.conflicts_preserved for record in self._records),
        }

    def export_jsonl(self, path: Union[str, Path]) -> Path:
        out_path = Path(path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8") as handle:
            for record in self._records:
                handle.write(json.dumps(record.to_dict(), sort_keys=True) + "\n")
        return out_path


def _build_record(
    *,
    request_id: str,
    adapter_source: str,
    upstream_raw_status: str,
    upstream_truth_status: str,
    verdict: Optional[str],
    location: Optional[str],
    missing_test: Optional[str],
    resolved_eids: List[str],
    had_error: bool,
    error_message: Optional[str],
    warrant_response: Optional[Dict[str, Any]],
    audit_log: Optional[ShadowAuditLog],
) -> ShadowWarrantRecord:
    timestamp = time.time()
    divergence_detected, divergence_kind = _classify_divergence(upstream_truth_status, verdict, had_error)
    conflicts_preserved = _verify_conflicts_preserved(upstream_truth_status, warrant_response)
    deterministic_payload = {
        "request_id": request_id,
        "adapter_source": adapter_source,
        "adapter_mode": ADAPTER_MODE,
        "upstream_raw_status": upstream_raw_status,
        "upstream_truth_status": upstream_truth_status,
        "warrant_verdict": verdict,
        "warrant_location": location,
        "missing_evidence_test_id": missing_test,
        "resolved_evidence_ids": resolved_eids,
        "divergence_detected": divergence_detected,
        "divergence_kind": divergence_kind,
        "world_verified_promotion": False,
        "conflicts_preserved": conflicts_preserved,
        "error_message": error_message,
        "warrant_response": warrant_response,
    }
    record = ShadowWarrantRecord(
        timestamp_unix=timestamp,
        record_sha256=_sha256_json(deterministic_payload),
        **deterministic_payload,
    )
    if audit_log is not None:
        audit_log.append(record)
    return record


def _execute_shadow(
    *,
    request_id: str,
    adapter_source: str,
    upstream_raw_status: str,
    upstream_truth_status: str,
    premises: List[Dict[str, Any]],
    decision: Dict[str, Any],
    evidence_registry: Optional[List[Dict[str, Any]]] = None,
    available_tests: Optional[List[Dict[str, Any]]] = None,
    audit_log: Optional[ShadowAuditLog] = None,
) -> ShadowWarrantRecord:
    request = {
        "schema_version": SCHEMA_VERSION,
        "request_id": request_id,
        "upstream_truth_status": upstream_truth_status,
        "premises": premises,
        "decision": decision,
        "evidence_registry": evidence_registry or [],
        "available_tests": available_tests or [],
    }
    verdict: Optional[str] = None
    location: Optional[str] = None
    missing_test: Optional[str] = None
    resolved_eids: List[str] = []
    response: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    had_error = False

    try:
        response = evaluate_warrant(request)
        verdict = response["verdict"]
        location = response["warrant_location"]
        missing_test = response["missing_evidence_test_id"]
        resolved_eids = list(response["resolved_evidence_ids"])
    except Exception as exc:  # Shadow Mode must never break the host path.
        had_error = True
        error_message = f"{type(exc).__name__}: {exc}"

    return _build_record(
        request_id=request_id,
        adapter_source=adapter_source,
        upstream_raw_status=upstream_raw_status,
        upstream_truth_status=upstream_truth_status,
        verdict=verdict,
        location=location,
        missing_test=missing_test,
        resolved_eids=resolved_eids,
        had_error=had_error,
        error_message=error_message,
        warrant_response=response,
        audit_log=audit_log,
    )


def _premise_from_sidecar(
    *,
    premise_id: str,
    source_id: str,
    verified: bool,
    sidecar: Optional[Mapping[str, Any]],
) -> Dict[str, Any]:
    """Build a premise fail-closed; never fabricate relation/scope or infer explicit linkage."""
    sidecar_data = sidecar or {}
    relation = sidecar_data.get("supports_relation")
    scope = sidecar_data.get("scope")
    link_status = sidecar_data.get("link_status")
    has_relation = isinstance(relation, str) and bool(relation.strip())
    has_scope = isinstance(scope, str) and bool(scope.strip())
    safe_link_status = link_status if link_status in ("explicit", "ambiguous") else "ambiguous"

    return {
        "premise_id": premise_id,
        "source_id": source_id,
        "verified": verified is True,
        "supports_relation": relation if has_relation else "unspecified",
        "scope": scope if has_scope else "unspecified",
        "link_status": safe_link_status if has_relation and has_scope else "ambiguous",
    }


def shadow_observe_burhan_kernel(
    *,
    kernel: Any,
    claim_id: str,
    evidence_records: Sequence[Mapping[str, Any]],
    target_decision: Mapping[str, Any],
    warrant_annotations: Optional[Mapping[str, Mapping[str, Any]]] = None,
    evidence_registry: Optional[List[Dict[str, Any]]] = None,
    available_tests: Optional[List[Dict[str, Any]]] = None,
    request_id: Optional[str] = None,
    audit_log: Optional[ShadowAuditLog] = None,
    assessment_snapshot: Optional[Mapping[str, Any]] = None,
) -> ShadowWarrantRecord:
    """Observe one claim assessment without mutating BURHAN.

    When a caller already assessed the claim in the same decision cycle, pass
    that exact snapshot to avoid a second read and preserve cycle consistency.
    """
    resolved_request_id = request_id or f"shadow-kernel-{claim_id}"
    try:
        if assessment_snapshot is not None:
            if not isinstance(assessment_snapshot, Mapping):
                raise TypeError("assessment_snapshot must be a mapping")
            if assessment_snapshot.get("claim_id") != claim_id:
                raise ValueError("assessment_snapshot claim_id does not match claim_id")
            assessment = assessment_snapshot
        else:
            assessment = kernel.assess_claim(claim_id)
        if not isinstance(assessment, Mapping):
            raise TypeError(f"Expected Mapping from assess_claim, got {type(assessment).__name__}")
        raw_state = str(assessment.get("state", "UNKNOWN"))
        upstream_status = map_burhan_state(raw_state)
    except Exception as exc:
        return _build_record(
            request_id=resolved_request_id,
            adapter_source="burhan_core.BurhanKernel",
            upstream_raw_status="ERROR",
            upstream_truth_status="UNKNOWN",
            verdict=None,
            location=None,
            missing_test=None,
            resolved_eids=[],
            had_error=True,
            error_message=f"{type(exc).__name__}: {exc}",
            warrant_response=None,
            audit_log=audit_log,
        )

    annotations = warrant_annotations or {}
    premises: List[Dict[str, Any]] = []
    for index, evidence_record in enumerate(evidence_records):
        premise_id = str(evidence_record.get("evidence_id") or f"{claim_id}_ev_{index}")
        source_id = str(
            evidence_record.get("issuer_entity_id")
            or evidence_record.get("signing_key_id")
            or evidence_record.get("source_id")
            or "unknown_source"
        )
        is_verified = (
            evidence_record.get("content_verified") is True
            and evidence_record.get("authenticated", evidence_record.get("metadata_valid", False)) is True
        )
        premises.append(
            _premise_from_sidecar(
                premise_id=premise_id,
                source_id=source_id,
                verified=is_verified,
                sidecar=annotations.get(premise_id),
            )
        )

    return _execute_shadow(
        request_id=resolved_request_id,
        adapter_source="burhan_core.BurhanKernel",
        upstream_raw_status=raw_state,
        upstream_truth_status=upstream_status,
        premises=premises,
        decision=dict(target_decision),
        evidence_registry=evidence_registry,
        available_tests=available_tests,
        audit_log=audit_log,
    )


def shadow_observe_al_mizan(
    *,
    assessment: Any,
    evidence_items: Iterable[Any],
    target_decision: Mapping[str, Any],
    warrant_annotations: Optional[Mapping[str, Mapping[str, Any]]] = None,
    evidence_registry: Optional[List[Dict[str, Any]]] = None,
    available_tests: Optional[List[Dict[str, Any]]] = None,
    request_id: str = "shadow-al-mizan",
    audit_log: Optional[ShadowAuditLog] = None,
) -> ShadowWarrantRecord:
    """Observe an Al-Mizan assessment without changing its decision."""
    raw_decision = _enum_value(getattr(assessment, "decision", "abstain"))
    upstream_status = map_al_mizan_decision(raw_decision)
    annotations = warrant_annotations or {}
    premises: List[Dict[str, Any]] = []
    for item in evidence_items:
        if getattr(item, "superseded", False) is True:
            continue
        premise_id = str(getattr(item, "evidence_id", ""))
        source_id = str(getattr(item, "source", "unknown_source"))
        premises.append(
            _premise_from_sidecar(
                premise_id=premise_id,
                source_id=source_id,
                verified=getattr(item, "verified", False) is True,
                sidecar=annotations.get(premise_id),
            )
        )
    return _execute_shadow(
        request_id=request_id,
        adapter_source="burhan.al_mizan.AlMizanGovernance",
        upstream_raw_status=raw_decision,
        upstream_truth_status=upstream_status,
        premises=premises,
        decision=dict(target_decision),
        evidence_registry=evidence_registry,
        available_tests=available_tests,
        audit_log=audit_log,
    )


def shadow_observe_evidence_bundle(
    *,
    bundle: Any,
    covenant_status: Any = "UNKNOWN",
    target_decision: Mapping[str, Any],
    warrant_annotations: Optional[Mapping[str, Mapping[str, Any]]] = None,
    evidence_registry: Optional[List[Dict[str, Any]]] = None,
    available_tests: Optional[List[Dict[str, Any]]] = None,
    request_id: str = "shadow-bundle",
    audit_log: Optional[ShadowAuditLog] = None,
) -> ShadowWarrantRecord:
    """Observe a BURHAN EvidenceBundle without mutating it."""
    raw_status = _enum_value(covenant_status)
    upstream_status = map_covenant_status(raw_status)
    adapter_id = str(getattr(bundle, "adapter_id", "unknown_adapter"))
    annotations = warrant_annotations or {}
    premises: List[Dict[str, Any]] = []
    for index, evidence in enumerate(getattr(bundle, "evidence", ())):
        observation = getattr(evidence, "observation", {}) or {}
        premise_id = str(
            observation.get("evidence_id")
            or observation.get("observation_id")
            or f"{adapter_id}_ev_{index}"
        )
        source_id = str(observation.get("source_id") or adapter_id)
        premises.append(
            _premise_from_sidecar(
                premise_id=premise_id,
                source_id=source_id,
                verified=observation.get("verified", False) is True,
                sidecar=annotations.get(premise_id),
            )
        )
    return _execute_shadow(
        request_id=request_id,
        adapter_source="burhan.truth.types.EvidenceBundle",
        upstream_raw_status=raw_status,
        upstream_truth_status=upstream_status,
        premises=premises,
        decision=dict(target_decision),
        evidence_registry=evidence_registry,
        available_tests=available_tests,
        audit_log=audit_log,
    )
