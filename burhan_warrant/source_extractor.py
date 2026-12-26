from __future__ import annotations
from typing import Any, Callable, Dict, Mapping
from .evidence_schema import SourceEvidenceRecord, build_source_evidence_record
from .taxonomy import EXTERNAL_TRUTH_STATUS, SCOPES, SOURCE_REPORTED_UNCERTAINTY, STATEMENT_MODES, SUPPORTS_RELATIONS

SourceExtractorFn = Callable[[str, str], Mapping[str, Any]]


def extract_blind_source_record(
    *, premise_id: str, source_id: str, evidence_text: str, verified: bool, extractor_fn: SourceExtractorFn,
) -> SourceEvidenceRecord:
    raw = extractor_fn(source_id, evidence_text)
    if not isinstance(raw, Mapping):
        raise TypeError("extractor_fn must return a mapping")
    sm = raw.get("statement_mode", "unspecified")
    sm = sm if sm in STATEMENT_MODES else "unspecified"
    rel = raw.get("supports_relation", "unspecified")
    rel = rel if rel in SUPPORTS_RELATIONS else "unspecified"
    sc = raw.get("scope", "unspecified")
    sc = sc if sc in SCOPES else "unspecified"
    unc = raw.get("source_reported_uncertainty", "explicitly_unknown")
    unc = unc if unc in SOURCE_REPORTED_UNCERTAINTY else "explicitly_unknown"
    tr = raw.get("external_truth_status", "UNKNOWN")
    tr = tr if tr in EXTERNAL_TRUTH_STATUS else "UNKNOWN"
    lk = "ambiguous" if (rel == "unspecified" or sc == "unspecified") else (raw.get("link_status") if raw.get("link_status") in ("explicit", "ambiguous") else "ambiguous")
    return build_source_evidence_record(
        premise_id=premise_id, source_id=source_id, evidence_text=evidence_text, verified=verified,
        statement_mode=sm, supports_relation=rel, scope=sc,
        source_reported_uncertainty=unc, external_truth_status=tr, link_status=lk,
    )


def evaluate_claim_against_sealed_source(
    source_record: SourceEvidenceRecord, *, request_id: str, target_relation: str, target_scope: str, error_cost: float = 0.85,
) -> Dict[str, Any]:
    from .engine import evaluate_warrant, validate_request
    req = source_record.to_warrant_request(request_id=request_id, target_relation=target_relation, target_scope=target_scope, error_cost=error_cost)
    validate_request(req)
    return evaluate_warrant(req)
