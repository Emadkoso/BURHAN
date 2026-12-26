"""Read-only adapter wrapping frozen `ebi_v01` (`EBI v0.1.1`) for UDT v0.1.

Strictly does NOT modify any file, state, or behavior inside `ebi_v01`.
Captures full canonical `replay_inputs` so `replay_trace()` can genuinely
re-execute `ebi_v01.engine.evaluate_transition()` and verify verdict + hash.
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Sequence, Tuple

from ebi_v01.engine import evaluate_transition
from ebi_v01.spec import (
    AssumptionRecord,
    AuthorityContext,
    EBI_VERSION,
    EpistemicClaim,
    EpistemicTransition,
    InferenceRuleSpec,
)
from udt_v01.hash_chain import TraceLog
from udt_v01.spec import TraceEvent

EBI_ADAPTER_ENGINE_NAME = "ebi"


def _serialize_claim(c: EpistemicClaim) -> Dict[str, Any]:
    return {
        "claim_id": c.claim_id,
        "statement": c.statement,
        "epistemic_role": c.epistemic_role,
        "inferential_mode": c.inferential_mode,
        "scope": c.scope,
        "epistemic_state": c.epistemic_state,
        "uncertainty_level": c.uncertainty_level,
        "conflict_state": c.conflict_state,
        "evidence_refs": list(c.evidence_refs),
        "declared_as_fact": c.declared_as_fact,
        "verified": c.verified,
    }


def _deserialize_claim(d: Mapping[str, Any]) -> EpistemicClaim:
    return EpistemicClaim(
        claim_id=str(d["claim_id"]),
        statement=str(d["statement"]),
        epistemic_role=str(d.get("epistemic_role", "supported_claim")),
        inferential_mode=str(d.get("inferential_mode", "descriptive")),
        scope=str(d.get("scope", "unspecified")),
        epistemic_state=str(d.get("epistemic_state", "known_claim")),
        uncertainty_level=str(d.get("uncertainty_level", "certain")),
        conflict_state=str(d.get("conflict_state", "none")),
        evidence_refs=tuple(str(x) for x in d.get("evidence_refs", ())),
        declared_as_fact=bool(d.get("declared_as_fact", True)),
        verified=bool(d.get("verified", True)),
    )


def serialize_transition(transition: EpistemicTransition) -> Dict[str, Any]:
    """Convert an `EpistemicTransition` into a pure JSON-serializable dict."""
    rule_dict: Optional[Dict[str, Any]] = None
    if transition.rule is not None:
        rule_dict = {
            "rule_id": transition.rule.rule_id,
            "allowed_input_modes": list(transition.rule.allowed_input_modes),
            "output_mode": transition.rule.output_mode,
            "required_preconditions": list(transition.rule.required_preconditions),
            "allows_scope_bridge": [list(p) for p in transition.rule.allows_scope_bridge],
        }
    auth_dict: Optional[Dict[str, Any]] = None
    if transition.authority is not None:
        auth_dict = {
            "authority_state": transition.authority.authority_state,
            "action_scope": transition.authority.action_scope,
            "granted_scopes": list(transition.authority.granted_scopes),
        }
    return {
        "transition_id": transition.transition_id,
        "boundary_level": transition.boundary_level,
        "input_claims": [_serialize_claim(c) for c in transition.input_claims],
        "output_claim": _serialize_claim(transition.output_claim),
        "rule": rule_dict,
        "assumptions": [
            {
                "assumption_id": a.assumption_id,
                "description": a.description,
                "verified": a.verified,
                "disclosed_as_fact": a.disclosed_as_fact,
            }
            for a in transition.assumptions
        ],
        "bridging_evidence_verified": transition.bridging_evidence_verified,
        "authority": auth_dict,
        "order_sensitive": transition.order_sensitive,
        "dependency_refs": list(transition.dependency_refs),
        "metadata": dict(transition.metadata),
    }


def deserialize_transition(data: Mapping[str, Any]) -> EpistemicTransition:
    """Reconstruct an immutable `EpistemicTransition` from serialized dict."""
    rule_raw = data.get("rule")
    rule = None
    if isinstance(rule_raw, Mapping):
        rule = InferenceRuleSpec(
            rule_id=str(rule_raw["rule_id"]),
            allowed_input_modes=tuple(str(x) for x in rule_raw.get("allowed_input_modes", ())),
            output_mode=str(rule_raw["output_mode"]),
            required_preconditions=tuple(str(x) for x in rule_raw.get("required_preconditions", ())),
            allows_scope_bridge=tuple(
                (str(p[0]), str(p[1])) for p in rule_raw.get("allows_scope_bridge", ())
            ),
        )
    auth_raw = data.get("authority")
    auth = None
    if isinstance(auth_raw, Mapping):
        auth = AuthorityContext(
            authority_state=str(auth_raw.get("authority_state", "unspecified")),
            action_scope=str(auth_raw.get("action_scope", "")),
            granted_scopes=tuple(str(x) for x in auth_raw.get("granted_scopes", ())),
        )
    return EpistemicTransition(
        transition_id=str(data["transition_id"]),
        boundary_level=str(data["boundary_level"]),
        input_claims=tuple(_deserialize_claim(c) for c in data.get("input_claims", ())),
        output_claim=_deserialize_claim(data["output_claim"]),
        rule=rule,
        assumptions=tuple(
            AssumptionRecord(
                assumption_id=str(a["assumption_id"]),
                description=str(a.get("description", "")),
                verified=bool(a.get("verified", False)),
                disclosed_as_fact=bool(a.get("disclosed_as_fact", False)),
            )
            for a in data.get("assumptions", ())
        ),
        bridging_evidence_verified=bool(data.get("bridging_evidence_verified", False)),
        authority=auth,
        order_sensitive=bool(data.get("order_sensitive", True)),
        dependency_refs=tuple(str(x) for x in data.get("dependency_refs", ())),
        metadata={str(k): str(v) for k, v in dict(data.get("metadata", {})).items()},
    )


def evaluate_and_log_ebi_transition(
    log: TraceLog,
    *,
    event_id: str,
    transition: EpistemicTransition,
    expected_upstream_event_ids: Sequence[str] = (),
    observed_upstream_event_ids: Optional[Sequence[str]] = None,
    timestamp_utc: Optional[str] = None,
) -> Tuple[TraceEvent, Dict[str, Any]]:
    """Run read-only EBI evaluation and append an `EBI_CHECK` event to `log`."""
    res = evaluate_transition(transition)
    summary = {
        "transition_id": res.transition_id,
        "boundary_level": res.boundary_level,
        "epistemic_verdict": res.epistemic_verdict,
        "authority_verdict": res.authority_verdict,
        "decision_verdict": res.decision_verdict,
        "violations": list(res.violations),
        "restrictions": list(res.restrictions),
        "undetermined_reasons": list(res.undetermined_reasons),
        "non_load_bearing_assumptions": list(res.non_load_bearing_assumptions),
        "effective_scope_meet": res.effective_scope_meet,
    }
    ev = log.append(
        event_id=event_id,
        stage="EBI_CHECK",
        payload=summary,
        expected_upstream_event_ids=expected_upstream_event_ids,
        observed_upstream_event_ids=observed_upstream_event_ids,
        timestamp_utc=timestamp_utc,
        engine_name=EBI_ADAPTER_ENGINE_NAME,
        engine_version=res.ebi_version,
        verdict=res.decision_verdict,
        engine_replay_hash=res.replay_hash,
        replay_inputs={"transition": serialize_transition(transition)},
    )
    return ev, summary


def replay_ebi_event(replay_inputs: Mapping[str, Any]) -> Tuple[str, str, str]:
    """Re-execute frozen `ebi_v01.engine.evaluate_transition` on stored inputs.

    Returns: `(engine_version, decision_verdict, replay_hash)`.
    """
    if "transition" not in replay_inputs or not isinstance(replay_inputs["transition"], Mapping):
        raise KeyError("missing 'transition' in replay_inputs")
    tr = deserialize_transition(replay_inputs["transition"])
    res = evaluate_transition(tr)
    return (res.ebi_version, res.decision_verdict, res.replay_hash)
