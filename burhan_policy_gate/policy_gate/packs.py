"""Declarative, versioned domain policy packs over native BURHAN ABIs."""
from __future__ import annotations

import uuid
from typing import Any

from burhan_warrant.engine import (
    ALLOWED_ASSUMPTION_STATUS, ALLOWED_LINK_STATUS, ALLOWED_RELATIONS,
    ALLOWED_UPSTREAM_STATUS,
)
from ebi_v01.spec import (
    BOUNDARY_LEVELS, CONFLICT_STATES, EPISTEMIC_STATES, INFERENTIAL_MODES,
    EPISSTEMIC_ROLES, SCOPE_DOMAIN_OF, UNCERTAINTY_LEVELS,
)
from gate_v01.policy import GATE_MODES, GATE_OUTCOMES

SCENARIOS = ("allow", "conflict", "unknown", "tampered")

PACKS = {
    "refunds": {
        "version": "refund-policy.v1",
        "description": "Refunds, returns, and payment disputes.",
        "disclaimer": "Operational policy check only; not financial, legal, or consumer-rights advice.",
        "scope": "policy_guidance",
        "request_type": "refund",
        "policy_id": "demo-merchant-returns-v1",
    },
    "legal_compliance": {
        "version": "legal-compliance.v1",
        "description": "Contract clause, authority-delegation, and policy-conflict consistency checks.",
        "disclaimer": "Decision-support / contract policy check only. NOT legal advice.",
        "scope": "policy_guidance",
        "request_type": "contract_policy_check",
        "policy_id": "demo-contract-authority-v1",
    },
    "medical_research": {
        "version": "medical-research.v1",
        "description": "Research-claim evidence and source-attestation consistency checks.",
        "disclaimer": "Research evidence consistency check only. NOT clinical diagnosis or medical advice.",
        "scope": "in_vitro",
        "request_type": "research_evidence_check",
        "policy_id": "demo-research-registry-v1",
    },
    "custom": {
        "version": "custom-policy.v1",
        "description": "Generic structured claim/evidence adapter for POST /decide using caller-supplied native EBI/Warrant fields.",
        "disclaimer": "Generic evidence and policy consistency check; outcomes depend on supplied structured inputs and configured trust anchors.",
        "scope": "policy_guidance",
        "request_type": "custom_policy_check",
        "policy_id": "demo-custom-policy-v1",
    },
}

def domains_payload() -> dict[str, Any]:
    return {"domains": [
        {"domain": key, "policy_version": value["version"],
         "description": value["description"], "disclaimer": value["disclaimer"],
         "scenario_keys": list(SCENARIOS)}
        for key, value in PACKS.items()
    ], "native_abi": {
        "warrant_upstream_truth_status": sorted(ALLOWED_UPSTREAM_STATUS),
        "warrant_relation": sorted(ALLOWED_RELATIONS),
        "warrant_link_status": sorted(ALLOWED_LINK_STATUS),
        "warrant_assumption_status": sorted(ALLOWED_ASSUMPTION_STATUS),
        "ebi_epistemic_role": sorted(EPISSTEMIC_ROLES),
        "ebi_inferential_mode": sorted(INFERENTIAL_MODES),
        "ebi_epistemic_state": sorted(EPISTEMIC_STATES),
        "ebi_uncertainty_level": sorted(UNCERTAINTY_LEVELS),
        "ebi_conflict_state": sorted(CONFLICT_STATES),
        "ebi_boundary_level": sorted(BOUNDARY_LEVELS),
        "ebi_scope": sorted(SCOPE_DOMAIN_OF),
        "gate_mode": sorted(GATE_MODES),
        "gate_outcome": sorted(GATE_OUTCOMES),
    }}

def build_demo_request(domain: str, scenario: str, issuer_id: str, signing_key: str) -> dict[str, Any]:
    """Create synthetic, server-signed evidence using the selected pack's native scope."""
    if domain not in PACKS:
        raise ValueError("domain must be one of: " + ", ".join(PACKS))
    if scenario not in SCENARIOS:
        raise ValueError("scenario must be one of: " + ", ".join(SCENARIOS))
    pack = PACKS[domain]
    request_id = "demo-" + domain + "-" + uuid.uuid4().hex
    binding = {"request_type": pack["request_type"], "transaction_id": "demo-case-1001",
               "policy_id": pack["policy_id"]}
    span = "Signed source record supports the scoped policy or research claim."
    from burhan_warrant.evidence_attestation import sign_evidence_registry_record
    record = sign_evidence_registry_record({
        "evidence_id": "demo-evidence-" + uuid.uuid4().hex,
        "premise_id": "demo-premise-1", "source_id": domain + "-source",
        "evidence_span": span, "verified": True, "context_binding": binding,
    }, issuer_key_id=issuer_id, signing_key=signing_key)
    if scenario == "tampered":
        record["signature"] = "0" * 64
    upstream = "CONTESTED" if scenario == "conflict" else "UNKNOWN" if scenario == "unknown" else "OK"
    state = "unknown" if scenario == "unknown" else "known_claim"
    conflict = "contested" if scenario == "conflict" else "none"
    claim = {
        "claim_id": "demo-claim", "statement": "The signed source supports the scoped check.",
        "epistemic_role": "supported_claim", "inferential_mode": "descriptive",
        "scope": pack["scope"], "epistemic_state": state,
        "uncertainty_level": "not_applicable" if state == "unknown" else "certain",
        "conflict_state": conflict, "evidence_refs": [record["evidence_id"]],
        "declared_as_fact": True, "verified": True,
    }
    return {
        "domain": domain, "policy_version": pack["version"], "request_id": request_id,
        "case": dict(binding, claim="The signed source supports the scoped check."),
        "warrant_request": {
            "schema_version": "warrant.v1", "request_id": request_id,
            "upstream_truth_status": upstream,
            "premises": [{
                "premise_id": "demo-premise-1", "source_id": domain + "-source",
                "verified": True, "supports_relation": "descriptive",
                "scope": pack["scope"], "link_status": "explicit", "evidence_span": span,
            }],
            "decision": {"target_relation": "descriptive", "target_scope": pack["scope"],
                         "error_cost": 0.2, "assumptions": []},
            "evidence_registry": [record], "available_tests": [],
        },
        "ebi_transition": {
            "transition_id": request_id + "-transition", "boundary_level": "claim",
            "input_claims": [dict(claim, claim_id="demo-input-claim")],
            "output_claim": dict(claim, claim_id="demo-output-claim"),
        },
    }
