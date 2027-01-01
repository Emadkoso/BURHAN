"""Refund/return/dispute policy adapter over the repository's real engines."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from typing import Any, Mapping

from burhan_warrant.engine import ALLOWED_UPSTREAM_STATUS
from ebi_v01.spec import (
    AssumptionRecord, AuthorityContext, EpistemicClaim, EpistemicTransition,
    InferenceRuleSpec,
)
from gate_v01.gate import EnforcementGate
from gate_v01.policy import GatePolicy
from gate_v01.warrant_adapter import evaluate_and_log_warrant, replay_warrant_event
from udt_v01.adapters.ebi_adapter import evaluate_and_log_ebi_transition
from udt_v01.hash_chain import TraceLog
from udt_v01.replay import DEFAULT_ENGINE_REPLAYERS, replay_trace
from .packs import PACKS


def _boolean(raw: Mapping[str, Any], key: str, default: bool) -> bool:
    """Reject truthy strings and numbers at the JSON trust boundary."""
    value = raw.get(key, default)
    if not isinstance(value, bool):
        raise ValueError(f"{key} must be a boolean")
    return value


def _claim(raw: Mapping[str, Any]) -> EpistemicClaim:
    return EpistemicClaim(
        claim_id=str(raw["claim_id"]),
        statement=str(raw["statement"]),
        epistemic_role=str(raw.get("epistemic_role", "supported_claim")),
        inferential_mode=str(raw.get("inferential_mode", "descriptive")),
        scope=str(raw.get("scope", "unspecified")),
        epistemic_state=str(raw.get("epistemic_state", "known_claim")),
        uncertainty_level=str(raw.get("uncertainty_level", "certain")),
        conflict_state=str(raw.get("conflict_state", "none")),
        evidence_refs=tuple(str(x) for x in raw.get("evidence_refs", ())),
        declared_as_fact=_boolean(raw, "declared_as_fact", True),
        verified=_boolean(raw, "verified", True),
    )


def parse_transition(raw: Mapping[str, Any]) -> EpistemicTransition:
    if not isinstance(raw, Mapping):
        raise ValueError("ebi_transition must be an object")
    inputs = raw.get("input_claims")
    output = raw.get("output_claim")
    if not isinstance(inputs, list) or not isinstance(output, Mapping):
        raise ValueError("ebi_transition requires input_claims[] and output_claim{}")
    rule_raw = raw.get("rule")
    rule = None
    if rule_raw is not None:
        if not isinstance(rule_raw, Mapping):
            raise ValueError("ebi_transition.rule must be an object")
        rule = InferenceRuleSpec(
            rule_id=str(rule_raw["rule_id"]),
            allowed_input_modes=tuple(str(x) for x in rule_raw.get("allowed_input_modes", ())),
            output_mode=str(rule_raw["output_mode"]),
            required_preconditions=tuple(str(x) for x in rule_raw.get("required_preconditions", ())),
            allows_scope_bridge=tuple((str(x[0]), str(x[1])) for x in rule_raw.get("allows_scope_bridge", ())),
        )
    authority_raw = raw.get("authority")
    authority = None
    if authority_raw is not None:
        if not isinstance(authority_raw, Mapping):
            raise ValueError("ebi_transition.authority must be an object")
        authority = AuthorityContext(
            authority_state=str(authority_raw.get("authority_state", "unspecified")),
            action_scope=str(authority_raw.get("action_scope", "")),
            granted_scopes=tuple(str(x) for x in authority_raw.get("granted_scopes", ())),
        )
    assumptions = raw.get("assumptions", [])
    if not isinstance(assumptions, list):
        raise ValueError("ebi_transition.assumptions must be an array")
    return EpistemicTransition(
        transition_id=str(raw["transition_id"]),
        boundary_level=str(raw["boundary_level"]),
        input_claims=tuple(_claim(x) for x in inputs),
        output_claim=_claim(output),
        rule=rule,
        assumptions=tuple(
            AssumptionRecord(
                assumption_id=str(x["assumption_id"]),
                description=str(x.get("description", "")),
                verified=_boolean(x, "verified", False),
                disclosed_as_fact=_boolean(x, "disclosed_as_fact", False),
            ) for x in assumptions
        ),
        bridging_evidence_verified=_boolean(raw, "bridging_evidence_verified", False),
        authority=authority,
        order_sensitive=_boolean(raw, "order_sensitive", True),
        dependency_refs=tuple(str(x) for x in raw.get("dependency_refs", ())),
        metadata={str(k): str(v) for k, v in dict(raw.get("metadata", {})).items()},
    )


def _jsonable_trace(log: TraceLog) -> list[dict[str, Any]]:
    return [asdict(event) for event in log.events]


def _replay(log: TraceLog):
    # UDT v0.1 registers EBI by default. Register the real Warrant adapter here,
    # without modifying udt_v01/replay.py or either frozen engine.
    replayers = dict(DEFAULT_ENGINE_REPLAYERS)
    replayers["burhan_warrant"] = replay_warrant_event
    return replay_trace(log.events, engine_replayers=replayers)


class RefundPolicyEngine:
    def __init__(self, evidence_verifier: Any = None, *, block_on_undetermined: bool = True) -> None:
        self.evidence_verifier = evidence_verifier
        self.block_on_undetermined = block_on_undetermined

    def decide(self, request: Mapping[str, Any]) -> dict[str, Any]:
        if not isinstance(request, Mapping):
            raise ValueError("request body must be a JSON object")
        request_id = request.get("request_id")
        if not isinstance(request_id, str) or not request_id.strip():
            raise ValueError("request_id is required")
        domain = request.get("domain", "refunds")
        if not isinstance(domain, str) or domain not in PACKS:
            raise ValueError("domain must be one of: " + ", ".join(PACKS))
        policy_version = request.get("policy_version", PACKS[domain]["version"])
        if not isinstance(policy_version, str) or not policy_version.strip():
            raise ValueError("policy_version must be a non-empty string")
        case = request.get("case")
        if not isinstance(case, Mapping):
            raise ValueError("case is required and must be an object")
        if domain == "refunds" and case.get("request_type") not in {"refund", "return", "dispute"}:
            raise ValueError("refunds case.request_type must be refund, return, or dispute")
        if domain != "refunds" and (not isinstance(case.get("request_type"), str) or not case["request_type"].strip()):
            raise ValueError("non-refund case.request_type must be a non-empty domain-specific string")
        for field_name in ("transaction_id", "policy_id"):
            value = case.get(field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("case.%s is required" % field_name)
        amount = case.get("requested_amount_minor")
        if amount is not None and (isinstance(amount, bool) or not isinstance(amount, int) or amount < 0):
            raise ValueError("case.requested_amount_minor must be a non-negative integer")
        currency = case.get("currency")
        if amount is not None and (not isinstance(currency, str) or len(currency) != 3 or not currency.isalpha() or currency.upper() != currency):
            raise ValueError("case.currency must be a three-letter uppercase code when amount is supplied")
        warrant_request_raw = request.get("warrant_request")
        if not isinstance(warrant_request_raw, dict):
            raise ValueError("warrant_request is required and must be an object")
        warrant_request = dict(warrant_request_raw)
        if warrant_request.get("upstream_truth_status", "OK") not in ALLOWED_UPSTREAM_STATUS:
            raise ValueError("warrant_request.upstream_truth_status must be OK, UNKNOWN, or CONTESTED")
        transition_raw = request.get("ebi_transition")
        if not isinstance(transition_raw, Mapping):
            raise ValueError("ebi_transition is required and must be an object")
        transition = parse_transition(transition_raw)
        request_hash = hashlib.sha256(
            json.dumps(dict(request), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        context_binding = {
            "request_type": str(case["request_type"]),
            "transaction_id": str(case["transaction_id"]),
            "policy_id": str(case["policy_id"]),
        }
        warrant_decision = warrant_request.get("decision")
        if not isinstance(warrant_decision, dict):
            raise ValueError("warrant_request.decision is required and must be an object")
        supplied_binding = warrant_decision.get("context_binding")
        if supplied_binding is not None and dict(supplied_binding) != context_binding:
            raise ValueError("warrant decision context_binding does not match case")
        warrant_request["decision"] = dict(warrant_decision, context_binding=context_binding)

        upstream = warrant_request.get("upstream_truth_status", "OK")
        claims = list(transition.input_claims) + [transition.output_claim]
        unknown_state = any(c.epistemic_state == "unknown" for c in claims)
        contested_state = any(c.conflict_state == "contested" for c in claims)
        reasons: list[str] = []
        if upstream == "UNKNOWN":
            reasons.append("WARRANT_UPSTREAM_UNKNOWN")
        elif upstream == "CONTESTED":
            reasons.append("WARRANT_UPSTREAM_CONTESTED")
        if unknown_state:
            reasons.append("EBI_EPISTEMIC_STATE_UNKNOWN")
        if contested_state:
            reasons.append("EBI_CONFLICT_STATE_CONTESTED")

        log = TraceLog()
        warrant_verdict = None
        ebi_epistemic = None
        ebi_decision = None
        gate_outcome = None
        gate_invoked = False
        allowed = False
        attestation_valid = None

        if reasons:
            # Preserve both native engine results in UDT, but short-circuit before GATE.
            w_event, w_summary = evaluate_and_log_warrant(
                log, event_id=request_id + ":warrant", warrant_request=warrant_request
            )
            e_event, e_summary = evaluate_and_log_ebi_transition(
                log, event_id=request_id + ":ebi", transition=transition
            )
            warrant_verdict = w_summary["verdict"]
            ebi_epistemic = e_summary["epistemic_verdict"]
            ebi_decision = e_summary["decision_verdict"]
            log.append(
                event_id=request_id + ":decision",
                stage="DECISION",
                payload={
                    "decision_id": request_id, "outcome": "BLOCK", "allowed": False,
                    "short_circuited_before_gate": True, "reason_codes": reasons,
                    "warrant_upstream_truth_status": upstream,
                    "ebi_epistemic_state_unknown": unknown_state,
                    "ebi_conflict_state_contested": contested_state,
                },
                expected_upstream_event_ids=(w_event.event_id, e_event.event_id),
                verdict="BLOCK",
            )
        else:
            gate = EnforcementGate(
                GatePolicy(mode="enforce", block_on_undetermined=self.block_on_undetermined),
                evidence_verifier=self.evidence_verifier,
            )
            gate_invoked = True
            gate_decision = gate.evaluate(
                log, decision_id=request_id,
                warrant_request=warrant_request, ebi_transition=transition,
            )
            warrant_verdict = gate_decision.warrant_verdict
            ebi_epistemic = gate_decision.ebi_epistemic_verdict
            ebi_decision = gate_decision.ebi_decision_verdict
            gate_outcome = gate_decision.outcome
            allowed = gate_decision.allowed
            reasons.extend(gate_decision.reasons)
            for event in log.events:
                if event.stage == "EVIDENCE_CHECK":
                    attestation_valid = event.payload.get("status") == "VALID"

        replay = _replay(log)
        if replay.overall_status != "VERIFIED":
            # Preserve the native GATE outcome; the product-level decision is
            # blocked independently when replay cannot be verified.
            allowed = False
            reasons.append("UDT_REPLAY_" + replay.overall_status)
        return {
            "decision": "ALLOW" if allowed else "BLOCK",
            "domain": domain,
            "gate_outcome": gate_outcome,
            "gate_invoked": gate_invoked,
            "reason_codes": list(dict.fromkeys(reasons)),
            "policy_version": policy_version,
            "case": dict(case),
            "request_hash": request_hash,
            "warrant_upstream_truth_status": upstream,
            "warrant_verdict": warrant_verdict,
            "ebi_epistemic_state": "unknown" if unknown_state else transition.output_claim.epistemic_state,
            "ebi_conflict_state": "contested" if contested_state else transition.output_claim.conflict_state,
            "ebi_epistemic_verdict": ebi_epistemic,
            "ebi_decision_verdict": ebi_decision,
            "attestation_valid": attestation_valid,
            "replay_status": replay.overall_status,
            "udt_trace": _jsonable_trace(log),
        }
