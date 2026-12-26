from __future__ import annotations
import hashlib, json
from dataclasses import asdict, dataclass
from typing import Any, Dict, List
from .taxonomy import TAXONOMY_VERSION, validate_taxonomy_values


def _sha256_canonical(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ProvenanceBlock:
    source_id: str
    evidence_span: str
    content_sha256: str
    verified: bool


@dataclass(frozen=True)
class EpistemicTruthBlock:
    source_reported_uncertainty: str
    external_truth_status: str


@dataclass(frozen=True)
class WarrantSignatureBlock:
    statement_mode: str
    supports_relation: str
    scope: str
    link_status: str


@dataclass(frozen=True)
class SourceEvidenceRecord:
    taxonomy_version: str
    premise_id: str
    provenance: ProvenanceBlock
    epistemic_truth: EpistemicTruthBlock
    warrant_signature: WarrantSignatureBlock
    source_record_sha256: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def to_warrant_request(
        self, *, request_id: str, target_relation: str, target_scope: str,
        error_cost: float = 0.85, assumptions: List[Dict[str, Any]] | None = None,
        evidence_registry: List[Dict[str, Any]] | None = None,
        available_tests: List[str] | None = None,
    ) -> Dict[str, Any]:
        return {
            "schema_version": "warrant.v1",
            "request_id": request_id,
            "upstream_truth_status": self.epistemic_truth.external_truth_status,
            "premises": [{
                "premise_id": self.premise_id,
                "source_id": self.provenance.source_id,
                "verified": self.provenance.verified,
                "supports_relation": self.warrant_signature.supports_relation,
                "scope": self.warrant_signature.scope,
                "link_status": self.warrant_signature.link_status,
            }],
            "decision": {
                "target_relation": target_relation,
                "target_scope": target_scope,
                "error_cost": error_cost,
                "assumptions": list(assumptions or []),
            },
            "evidence_registry": list(evidence_registry or []),
            "available_tests": list(available_tests or ["verify_bridging_assumption", "transportability_audit", "interventional_rct"]),
        }


def build_source_evidence_record(
    *, premise_id: str, source_id: str, evidence_text: str, verified: bool,
    statement_mode: str, supports_relation: str, scope: str,
    source_reported_uncertainty: str, external_truth_status: str, link_status: str,
) -> SourceEvidenceRecord:
    if not premise_id.strip() or not source_id.strip() or not evidence_text.strip():
        raise ValueError("premise_id, source_id, and evidence_text must be non-empty")
    validate_taxonomy_values(
        statement_mode=statement_mode, supports_relation=supports_relation, scope=scope,
        source_reported_uncertainty=source_reported_uncertainty,
        external_truth_status=external_truth_status, link_status=link_status,
    )
    prov = ProvenanceBlock(source_id, evidence_text, hashlib.sha256(evidence_text.encode("utf-8")).hexdigest(), bool(verified))
    truth = EpistemicTruthBlock(source_reported_uncertainty, external_truth_status)
    sig = WarrantSignatureBlock(statement_mode, supports_relation, scope, link_status)
    seal = {"taxonomy_version": TAXONOMY_VERSION, "premise_id": premise_id, "provenance": asdict(prov), "epistemic_truth": asdict(truth), "warrant_signature": asdict(sig)}
    return SourceEvidenceRecord(TAXONOMY_VERSION, premise_id, prov, truth, sig, _sha256_canonical(seal))
