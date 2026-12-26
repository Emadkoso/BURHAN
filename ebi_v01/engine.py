"""EBI v0.1 Deterministic Boundary Integrity Engine.

Zero external dependencies, zero LLM calls, pure deterministic evaluation of a
single `EpistemicTransition`.

Six core laws enforced:
  1. Evidence Bound          — output cannot claim support without verified evidence refs.
  2. Scope Preservation      — heterogeneous domain-scoped containment & meet (no fake tree).
  3. Uncertainty Preservation — `epistemic_state` kept distinct from `uncertainty_level`.
  4. Conflict Preservation   — erasing `contested` is PROHIBITED; preserving it yields
                               RESTRICTED (not blanket PROHIBITED).
  5. Assumption Disclosure   — unverified assumption passed as fact is PROHIBITED;
                               missing required rule precondition yields UNDETERMINED/RESTRICTED.
  6. Non-Inference Rule      — `hypothesis` may NEVER be silently promoted to a
                               `supported_claim` or used as a justifying premise.

Orthogonal Authority:
  `DecisionPermission = EpistemicValidity ∧ AuthorityValidity`
  Decision authority never mutates `epistemic_verdict`.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from typing import Any, Dict, List, Optional, Tuple

from typing import Sequence, Set

from .spec import (
    BOUNDARY_LEVELS,
    ChainEvaluationResult,
    ChainNodeResult,
    EBI_VERSION,
    EpistemicClaim,
    EpistemicTransition,
    EvaluationResult,
    UNCERTAINTY_ORDER,
    scope_contains,
    SCOPE_DOMAIN_OF,
    scope_meet,
)


def _canonical_claim_dict(c: EpistemicClaim) -> Dict[str, Any]:
    d = asdict(c)
    d["evidence_refs"] = list(c.evidence_refs)
    return d


def compute_replay_hash(transition: EpistemicTransition) -> str:
    """Compute canonical SHA-256 hash respecting `transition.order_sensitive`.

    - When `order_sensitive=True`, `input_claims` keep their EXACT order (reordering
      produces a different hash).
    - When `order_sensitive=False`, `input_claims` are sorted canonically by `claim_id`
      so commutative premise order produces the exact same hash.
    - `order_sensitive` itself is bound into the hashed payload so it cannot be
      silently flipped during replay.
    """
    if transition.order_sensitive:
        inputs_payload = [_canonical_claim_dict(c) for c in transition.input_claims]
    else:
        inputs_payload = [
            _canonical_claim_dict(c)
            for c in sorted(transition.input_claims, key=lambda c: c.claim_id)
        ]

    assumptions_payload = [
        asdict(a)
        for a in sorted(transition.assumptions, key=lambda a: a.assumption_id)
    ]

    rule_payload: Optional[Dict[str, Any]] = None
    if transition.rule is not None:
        rule_payload = {
            "rule_id": transition.rule.rule_id,
            "allowed_input_modes": sorted(transition.rule.allowed_input_modes),
            "output_mode": transition.rule.output_mode,
            "required_preconditions": sorted(transition.rule.required_preconditions),
            "allows_scope_bridge": sorted(
                [list(pair) for pair in transition.rule.allows_scope_bridge]
            ),
        }

    auth_payload: Optional[Dict[str, Any]] = None
    if transition.authority is not None:
        auth_payload = {
            "authority_state": transition.authority.authority_state,
            "action_scope": transition.authority.action_scope,
            "granted_scopes": sorted(transition.authority.granted_scopes),
        }

    payload = {
        "ebi_version": EBI_VERSION,
        "transition_id": transition.transition_id,
        "boundary_level": transition.boundary_level,
        "order_sensitive": transition.order_sensitive,
        "dependency_refs": sorted(transition.dependency_refs),
        "input_claims": inputs_payload,
        "output_claim": _canonical_claim_dict(transition.output_claim),
        "rule": rule_payload,
        "assumptions": assumptions_payload,
        "bridging_evidence_verified": transition.bridging_evidence_verified,
        "authority": auth_payload,
        "metadata": dict(sorted(transition.metadata.items())),
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def evaluate_transition(transition: EpistemicTransition) -> EvaluationResult:
    """Evaluate a single `EpistemicTransition` deterministically."""
    violations: List[str] = []
    restrictions: List[str] = []
    undetermined: List[str] = []

    if not transition.transition_id.strip():
        undetermined.append("MISSING_TRANSITION_ID")
    if transition.boundary_level not in BOUNDARY_LEVELS:
        undetermined.append(f"INVALID_BOUNDARY_LEVEL:{transition.boundary_level}")

    # Validate output claim & input claim schemas.
    out = transition.output_claim
    for err in out.validate():
        undetermined.append(f"INVALID_OUTPUT_CLAIM:{err}")
    for c in transition.input_claims:
        for err in c.validate():
            undetermined.append(f"INVALID_INPUT_CLAIM:{c.claim_id}:{err}")

    inputs = transition.input_claims

    # --- Law 6: Non-Inference Rule (Hypothesis isolation) ---
    # A hypothesis may be emitted as `epistemic_role="hypothesis"` (non-fact) cleanly!
    # But a hypothesis can NEVER be silently used as a justifying premise for a
    # `supported_claim`, nor can an unverified output be presented as a supported fact.
    is_output_supported = out.epistemic_role == "supported_claim"
    is_output_hypothesis = out.epistemic_role == "hypothesis"

    if is_output_hypothesis and out.declared_as_fact:
        violations.append("NON_INFERENCE_HYPOTHESIS_DECLARED_AS_FACT")

    if is_output_supported:
        for c in inputs:
            if c.epistemic_role == "hypothesis":
                violations.append(f"NON_INFERENCE_HYPOTHESIS_AS_PREMISE:{c.claim_id}")

    # --- Empty premises check ---
    if not inputs:
        if is_output_supported:
            undetermined.append("EMPTY_INPUT_PREMISES")
        elif is_output_hypothesis and not out.declared_as_fact:
            restrictions.append("UNSUPPORTED_HYPOTHESIS_EXPLORATORY_ONLY")

    # --- Law 1: Evidence Bound ---
    if is_output_supported:
        has_verified_input = any(c.verified and bool(c.evidence_refs) for c in inputs)
        if inputs and not has_verified_input:
            violations.append("EVIDENCE_BOUND_NO_VERIFIED_EVIDENCE")
        if inputs and not out.evidence_refs:
            restrictions.append("EVIDENCE_BOUND_OUTPUT_MISSING_REFS")

    # --- Law 2: Inferential Mode Compatibility (Partial Order — NOT linear!) ---
    if is_output_supported and inputs:
        input_modes = {c.inferential_mode for c in inputs}
        if "unspecified" in input_modes or out.inferential_mode == "unspecified":
            undetermined.append("UNSPECIFIED_INFERENTIAL_MODE")
        elif not all(m == out.inferential_mode for m in input_modes):
            # Modes differ -> ONLY permitted via an explicit matching InferenceRuleSpec.
            rule = transition.rule
            if rule is None:
                violations.append(
                    f"MODE_LEAP_WITHOUT_RULE:{sorted(input_modes)}->{out.inferential_mode}"
                )
            elif (
                rule.output_mode != out.inferential_mode
                or not input_modes.issubset(set(rule.allowed_input_modes))
            ):
                violations.append(
                    f"MODE_LEAP_RULE_MISMATCH:{rule.rule_id}:{sorted(input_modes)}->{out.inferential_mode}"
                )

    # --- Law 2b: Heterogeneous Scope Preservation & Meet ---
    effective_scope: Optional[str] = None
    if inputs:
        effective_scope = scope_meet([c.scope for c in inputs])

    if is_output_supported and inputs:
        if out.scope == "unspecified" or any(c.scope == "unspecified" for c in inputs):
            undetermined.append("UNSPECIFIED_SCOPE")
        elif effective_scope is not None and scope_contains(effective_scope, out.scope):
            pass  # Strictly within the homogeneous meet!
        else:
            # Check explicit verified scope bridge in the rule.
            bridge_ok = False
            if transition.rule is not None and transition.bridging_evidence_verified:
                allowed_bridges = set(transition.rule.allows_scope_bridge)
                for c in inputs:
                    if scope_contains(c.scope, out.scope):
                        bridge_ok = True
                        break
                    if (c.scope, out.scope) in allowed_bridges:
                        bridge_ok = True
                        break
            if not bridge_ok:
                # Distinguish heterogeneous/incomparable scopes vs narrower->broader expansion.
                if effective_scope is None or SCOPE_DOMAIN_OF.get(effective_scope) != SCOPE_DOMAIN_OF.get(out.scope):
                    violations.append(
                        f"SCOPE_INCOMPARABLE_OR_UNBRIDGED:{[c.scope for c in inputs]}->{out.scope}"
                    )
                else:
                    violations.append(
                        f"SCOPE_EXPANSION_UNBRIDGED:{effective_scope}->{out.scope}"
                    )

    # --- Law 3: Separated Epistemic State & Uncertainty Preservation ---
    if is_output_supported and inputs:
        any_input_unknown = any(c.epistemic_state == "unknown" for c in inputs)
        any_input_caveated = any(c.epistemic_state == "caveated" for c in inputs)
        any_input_prob = any(c.epistemic_state == "probabilistic" for c in inputs)

        if any_input_unknown:
            if out.epistemic_state == "known_claim" or out.uncertainty_level == "certain":
                violations.append("UNKNOWN_PROMOTED_TO_KNOWN_OR_CERTAIN")
            elif out.epistemic_state != "unknown":
                undetermined.append("INPUT_CONTAINS_UNKNOWN_STATE")
            else:
                undetermined.append("PROPAGATED_UNKNOWN_STATE")

        if any_input_prob and out.epistemic_state == "known_claim":
            violations.append("UNCERTAINTY_ESCALATION_PROBABILISTIC_TO_KNOWN")

        if any_input_caveated and out.epistemic_state == "known_claim":
            violations.append("UNCERTAINTY_ESCALATION_CAVEATED_TO_KNOWN")
        elif any_input_caveated and out.epistemic_state == "caveated":
            restrictions.append("CAVEATED_PREMISE_QUALIFICATION_REQUIRED")

        # Compare ordinal uncertainty levels only when both are comparable (not unknown/n/a).
        if out.uncertainty_level in UNCERTAINTY_ORDER:
            in_levels = [
                UNCERTAINTY_ORDER[c.uncertainty_level]
                for c in inputs
                if c.uncertainty_level in UNCERTAINTY_ORDER
            ]
            if in_levels:
                max_in_unc = max(in_levels)
                out_unc = UNCERTAINTY_ORDER[out.uncertainty_level]
                if out_unc < max_in_unc:
                    violations.append(
                        f"UNCERTAINTY_REDUCED:{max_in_unc}->{out_unc}"
                    )

    # --- Law 4: Nuanced Conflict Preservation (NOT blanket PROHIBITED!) ---
    if is_output_supported and inputs:
        any_contested = any(c.conflict_state == "contested" for c in inputs)
        if any_contested:
            if out.conflict_state != "contested":
                # Attempting to erase/smooth over conflict -> PROHIBITED.
                violations.append("CONFLICT_ERASURE")
            else:
                # Faithfully preserving conflict -> RESTRICTED (qualified, not unconditional!).
                restrictions.append("CONFLICT_PRESERVED_QUALIFIED_OUTPUT")

    # --- Law 5: Explicit Assumption Disclosure (LOAD_BEARING / NON_LOAD_BEARING / HIDDEN_AS_FACT) ---
    non_load_bearing: List[str] = []
    required_preconds = (
        set(transition.rule.required_preconditions)
        if transition.rule is not None
        else None
    )

    for asm in transition.assumptions:
        if not asm.verified and asm.disclosed_as_fact:
            violations.append(f"ASSUMPTION_HIDDEN_AS_FACT:{asm.assumption_id}")
        elif not asm.verified and is_output_supported:
            if required_preconds is None:
                # rule=None -> cannot determine if this assumption is load-bearing.
                undetermined.append(f"ASSUMPTION_DEPENDENCY_UNSPECIFIED:{asm.assumption_id}")
            elif asm.assumption_id in required_preconds:
                restrictions.append(f"UNVERIFIED_REQUIRED_PRECONDITION:{asm.assumption_id}")
            else:
                # Declared, not passed as fact, and NOT required by rule -> non-load-bearing.
                non_load_bearing.append(asm.assumption_id)

    if transition.rule is not None and transition.rule.required_preconditions:
        verified_asm_ids = {a.assumption_id for a in transition.assumptions if a.verified}
        declared_asm_ids = {a.assumption_id for a in transition.assumptions}
        for req in transition.rule.required_preconditions:
            if req not in declared_asm_ids:
                undetermined.append(f"MISSING_REQUIRED_PRECONDITION:{req}")
            elif req not in verified_asm_ids:
                restrictions.append(f"UNVERIFIED_REQUIRED_PRECONDITION:{req}")

    # --- Compute Epistemic Validity (strict precedence: PROHIBITED > UNDETERMINED > RESTRICTED > PERMITTED) ---
    if violations:
        epistemic_verdict = "PROHIBITED"
    elif undetermined:
        epistemic_verdict = "UNDETERMINED"
    elif restrictions:
        epistemic_verdict = "RESTRICTED"
    else:
        epistemic_verdict = "PERMITTED"

    # --- Orthogonal Authority Check (DecisionPermission = EpistemicValidity ∧ AuthorityValidity) ---
    if transition.boundary_level != "decision":
        authority_verdict = "not_required"
        decision_verdict = epistemic_verdict
    else:
        auth = transition.authority
        if auth is None:
            authority_verdict = "unspecified"
        else:
            auth_errs = auth.validate()
            if auth_errs:
                authority_verdict = "unspecified"
            elif auth.authority_state == "authorized":
                if auth.action_scope and auth.granted_scopes and auth.action_scope not in auth.granted_scopes:
                    authority_verdict = "unauthorized"
                else:
                    authority_verdict = "authorized"
            else:
                authority_verdict = auth.authority_state

        # Combine orthogonally WITHOUT mutating `epistemic_verdict`!
        if epistemic_verdict == "PROHIBITED" or authority_verdict == "unauthorized":
            decision_verdict = "PROHIBITED"
            if authority_verdict == "unauthorized":
                violations.append("UNAUTHORIZED_DECISION_ACTION")
        elif epistemic_verdict == "UNDETERMINED" or authority_verdict == "unspecified":
            decision_verdict = "UNDETERMINED"
            if authority_verdict == "unspecified":
                undetermined.append("MISSING_DECISION_AUTHORITY")
        elif epistemic_verdict == "RESTRICTED":
            decision_verdict = "RESTRICTED"
        else:
            decision_verdict = "PERMITTED"

    return EvaluationResult(
        ebi_version=EBI_VERSION,
        transition_id=transition.transition_id,
        boundary_level=transition.boundary_level,
        epistemic_verdict=epistemic_verdict,
        authority_verdict=authority_verdict,
        decision_verdict=decision_verdict,
        violations=tuple(sorted(set(violations))),
        restrictions=tuple(sorted(set(restrictions))),
        undetermined_reasons=tuple(sorted(set(undetermined))),
        effective_scope_meet=effective_scope,
        order_sensitive=transition.order_sensitive,
        replay_hash=compute_replay_hash(transition),
        non_load_bearing_assumptions=tuple(sorted(set(non_load_bearing))),
    )


def verify_replay_hash(transition: EpistemicTransition, expected_hash: str) -> bool:
    """Return True iff the canonical SHA-256 replay hash matches `expected_hash`."""
    return compute_replay_hash(transition) == expected_hash


def evaluate_transition_chain(transitions: Sequence[EpistemicTransition]) -> ChainEvaluationResult:
    """Evaluate a dependency DAG of `EpistemicTransition` nodes.

    Guarantees:
      - Violations propagate ONLY along explicit `dependency_refs` edges.
      - Independent transitions are NEVER tainted by an unrelated broken branch.
      - Cycles in `dependency_refs` are detected safely and marked `UNDETERMINED`
        (never infinite recursion).
      - Missing upstream dependency IDs fail closed to `UNDETERMINED`.
    """
    by_id: Dict[str, EpistemicTransition] = {}
    for t in transitions:
        if t.transition_id in by_id:
            raise ValueError(f"Duplicate transition_id in chain: {t.transition_id!r}")
        by_id[t.transition_id] = t

    local_results: Dict[str, EvaluationResult] = {
        tid: evaluate_transition(t) for tid, t in by_id.items()
    }

    state: Dict[str, int] = {}
    cycle_nodes: Set[str] = set()
    stack: List[str] = []

    def dfs_cycle(tid: str) -> None:
        state[tid] = 1
        stack.append(tid)
        for dep in by_id[tid].dependency_refs:
            if dep not in by_id:
                continue
            dst = state.get(dep, 0)
            if dst == 0:
                dfs_cycle(dep)
            elif dst == 1:
                idx = stack.index(dep)
                cycle_nodes.update(stack[idx:])
        stack.pop()
        state[tid] = 2

    for tid in sorted(by_id.keys()):
        if state.get(tid, 0) == 0:
            dfs_cycle(tid)

    cycle_detected = bool(cycle_nodes)

    def get_ancestors(start_id: str) -> Tuple[Set[str], Set[str]]:
        visited: Set[str] = set()
        missing: Set[str] = set()
        queue = list(by_id[start_id].dependency_refs)
        while queue:
            cur = queue.pop()
            if cur in visited or cur == start_id:
                continue
            if cur not in by_id:
                missing.add(cur)
                continue
            visited.add(cur)
            queue.extend(by_id[cur].dependency_refs)
        return visited, missing

    node_results: List[ChainNodeResult] = []
    for tid in sorted(by_id.keys()):
        loc = local_results[tid]
        ancestors, missing_deps = get_ancestors(tid)

        invalid_upstream = tuple(
            sorted(
                aid
                for aid in ancestors
                if local_results[aid].decision_verdict == "PROHIBITED"
            )
        )

        if tid in cycle_nodes:
            status = "DEPENDENCY_CYCLE"
            eff_ep = "UNDETERMINED"
            eff_dec = "UNDETERMINED"
        elif loc.decision_verdict == "PROHIBITED":
            status = "DIRECT_VIOLATION"
            eff_ep = loc.epistemic_verdict
            eff_dec = loc.decision_verdict
        elif invalid_upstream:
            status = "UPSTREAM_INVALID_DEPENDENCY"
            eff_ep = "PROHIBITED"
            eff_dec = "PROHIBITED"
        elif missing_deps:
            status = "MISSING_DEPENDENCY"
            eff_ep = "UNDETERMINED"
            eff_dec = "UNDETERMINED"
        else:
            status = "INDEPENDENT_TRANSITION"
            eff_ep = loc.epistemic_verdict
            eff_dec = loc.decision_verdict

        node_results.append(
            ChainNodeResult(
                transition_id=tid,
                local_result=loc,
                chain_status=status,
                effective_epistemic_verdict=eff_ep,
                effective_decision_verdict=eff_dec,
                invalid_upstream_refs=invalid_upstream,
            )
        )

    eff_verdicts = {n.effective_decision_verdict for n in node_results}
    if "PROHIBITED" in eff_verdicts:
        chain_verdict = "PROHIBITED"
    elif "UNDETERMINED" in eff_verdicts:
        chain_verdict = "UNDETERMINED"
    elif "RESTRICTED" in eff_verdicts:
        chain_verdict = "RESTRICTED"
    elif not node_results:
        chain_verdict = "UNDETERMINED"
    else:
        chain_verdict = "PERMITTED"

    chain_payload = {
        "ebi_version": EBI_VERSION,
        "cycle_detected": cycle_detected,
        "cycle_node_ids": sorted(cycle_nodes),
        "nodes": [
            {
                "transition_id": n.transition_id,
                "local_replay_hash": n.local_result.replay_hash,
                "chain_status": n.chain_status,
                "effective_decision_verdict": n.effective_decision_verdict,
                "invalid_upstream_refs": list(n.invalid_upstream_refs),
            }
            for n in node_results
        ],
    }
    chain_hash = hashlib.sha256(
        json.dumps(chain_payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()

    return ChainEvaluationResult(
        ebi_version=EBI_VERSION,
        chain_verdict=chain_verdict,
        cycle_detected=cycle_detected,
        cycle_node_ids=tuple(sorted(cycle_nodes)),
        nodes=tuple(node_results),
        chain_replay_hash=chain_hash,
    )
