"""EBI v0.1 Formal Specification: Types, Product Partial Orders & Scope Algebra.

Design principles (zero LLM calls, zero external dependencies):
  1. Product Partial Order (NOT a single linear ladder):
       - `epistemic_role`: supported_claim | hypothesis | assumption
       - `inferential_mode`: descriptive | correlational | predictive | interventional
         | normative | unspecified (mutually incomparable unless bridged by rule)
       - `epistemic_state`: known_claim | probabilistic | caveated | unknown
         (categorical status — `unknown` is NOT a low probability)
       - `uncertainty_level`: certain | high_confidence | moderate_confidence
         | low_confidence | not_applicable (ordinal only when applicable)
       - `conflict_state`: none | contested
  2. Heterogeneous Scope Algebra:
       - Distinct domain families (`biomedical`, `software_ops`, `governance_policy`,
         `general`) with explicit directed containment edges ONLY within a family.
       - Cross-family scopes (e.g., `in_vitro`, `production`, `policy_guidance`) are
         strictly incomparable (`scope_contains` is False, `scope_meet` is None).
  3. Orthogonal Authority:
       - `DecisionPermission = EpistemicValidity ∧ AuthorityValidity`
       - Authorization is never a higher rung of epistemic strength.
  4. Explicit Assumptions:
       - Every rule declares `required_preconditions`; unstated prose assumptions are
         NOT claimed to be detected by this deterministic kernel.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, FrozenSet, List, Mapping, Optional, Set, Tuple

EBI_VERSION = "ebi.v0.1.1"

# --- Enumerations / Allowed Sets ---

EPISSTEMIC_ROLES: FrozenSet[str] = frozenset({
    "supported_claim",
    "hypothesis",
    "assumption",
})

INFERENTIAL_MODES: FrozenSet[str] = frozenset({
    "descriptive",
    "correlational",
    "predictive",
    "interventional",
    "normative",
    "unspecified",
})

# Separated categorical epistemic state (unknown != low probability).
EPISTEMIC_STATES: FrozenSet[str] = frozenset({
    "known_claim",
    "probabilistic",
    "caveated",
    "unknown",
})

# Ordinal uncertainty level (used only when epistemic_state != "unknown").
UNCERTAINTY_LEVELS: FrozenSet[str] = frozenset({
    "certain",
    "high_confidence",
    "moderate_confidence",
    "low_confidence",
    "not_applicable",
})

# Higher value = GREATER uncertainty (more conservative).
UNCERTAINTY_ORDER: Mapping[str, int] = {
    "certain": 0,
    "high_confidence": 1,
    "moderate_confidence": 2,
    "low_confidence": 3,
}

CONFLICT_STATES: FrozenSet[str] = frozenset({
    "none",
    "contested",
})

BOUNDARY_LEVELS: FrozenSet[str] = frozenset({
    "claim",
    "inference",
    "decision",
})

AUTHORITY_STATES: FrozenSet[str] = frozenset({
    "authorized",
    "unauthorized",
    "unspecified",
})

VERDICTS: FrozenSet[str] = frozenset({
    "PERMITTED",
    "RESTRICTED",
    "PROHIBITED",
    "UNDETERMINED",
})

# --- Heterogeneous Scope Algebra (Domain-Scoped Partial Order) ---

# Maps each known scope to its domain family.
SCOPE_DOMAIN_OF: Mapping[str, str] = {
    # biomedical family
    "in_vitro": "biomedical",
    "animal_study": "biomedical",
    "clinical_pilot": "biomedical",
    "human_clinical": "biomedical",
    # software_ops family
    "local_unit": "software_ops",
    "dev_staging": "software_ops",
    "canary_prod": "software_ops",
    "production": "software_ops",
    # inventory operations are independent of software deployment scopes
    "inventory_location": "inventory_ops",
    # governance_policy family
    "draft_guidance": "governance_policy",
    "policy_guidance": "governance_policy",
    # execution compliance is explicitly a separate family from policy prose!
    "executed_compliance": "compliance_execution",
    # general / unspecified
    "unspecified": "unspecified",
}

# Directed "narrower -> broader" edges ONLY within homogeneous families.
# Containment semantics: `scope_contains(outer, inner)` means evidence valid for
# `outer` also covers `inner` (broader evidence supports narrower target).
_DIRECT_BROADER_TO_NARROWER: Mapping[str, Tuple[str, ...]] = {
    # biomedical: broader human clinical evidence covers narrower pilot/lab scopes
    "human_clinical": ("clinical_pilot",),
    "clinical_pilot": ("animal_study",),
    "animal_study": ("in_vitro",),
    # software_ops: production evidence covers canary/staging/local
    "production": ("canary_prod",),
    "canary_prod": ("dev_staging",),
    "dev_staging": ("local_unit",),
    # governance_policy: finalized policy guidance covers draft guidance
    "policy_guidance": ("draft_guidance",),
    # Notice: NO edge between `policy_guidance` and `executed_compliance`,
    # and NO edges across distinct families!
}


def _narrower_closure(scope: str) -> Set[str]:
    """Return {scope} plus all strictly narrower scopes inside its domain family."""
    if scope not in SCOPE_DOMAIN_OF or scope == "unspecified":
        return set()
    visited: Set[str] = {scope}
    stack = [scope]
    while stack:
        cur = stack.pop()
        for child in _DIRECT_BROADER_TO_NARROWER.get(cur, ()):
            if child not in visited:
                visited.add(child)
                stack.append(child)
    return visited


def scopes_comparable(a: str, b: str) -> bool:
    """True iff `a` and `b` belong to the same known domain family and are ordered."""
    if a not in SCOPE_DOMAIN_OF or b not in SCOPE_DOMAIN_OF:
        return False
    if a == "unspecified" or b == "unspecified":
        return False
    if SCOPE_DOMAIN_OF[a] != SCOPE_DOMAIN_OF[b]:
        return False
    return (b in _narrower_closure(a)) or (a in _narrower_closure(b))


def scope_contains(evidence_scope: str, target_scope: str) -> bool:
    """Return True iff `evidence_scope` legitimately covers `target_scope`.

    - Reflexive for known non-unspecified scopes: `scope_contains(s, s) == True`.
    - Cross-family or unspecified scopes always return False.
    - Narrower evidence (e.g., `in_vitro`) NEVER contains broader target (`human_clinical`).
    """
    if evidence_scope not in SCOPE_DOMAIN_OF or target_scope not in SCOPE_DOMAIN_OF:
        return False
    if evidence_scope == "unspecified" or target_scope == "unspecified":
        return False
    if SCOPE_DOMAIN_OF[evidence_scope] != SCOPE_DOMAIN_OF[target_scope]:
        return False
    return target_scope in _narrower_closure(evidence_scope)


def scope_meet(scopes: Tuple[str, ...] | List[str]) -> Optional[str]:
    """Greatest common covered scope (meet / intersection) across `scopes`.

    Returns:
      - The narrowest shared scope covered by EVERY scope in `scopes`, OR
      - `None` if `scopes` is empty, contains `unspecified`/unknown, or spans
        incomparable domain families (heterogeneous scopes).
    """
    if not scopes:
        return None
    common: Optional[Set[str]] = None
    first_domain: Optional[str] = None
    for s in scopes:
        if s not in SCOPE_DOMAIN_OF or s == "unspecified":
            return None
        dom = SCOPE_DOMAIN_OF[s]
        if first_domain is None:
            first_domain = dom
        elif dom != first_domain:
            return None  # Heterogeneous domain families -> no meet!
        cov = _narrower_closure(s)
        common = cov if common is None else (common & cov)
    if not common:
        return None
    # Greatest lower bound = the unique element in `common` that covers all others in `common`.
    for candidate in sorted(common):
        if all(other in _narrower_closure(candidate) for other in common):
            return candidate
    return None


# --- Dataclasses (Immutable Canonical Records) ---

@dataclass(frozen=True)
class EpistemicClaim:
    """Immutable vector representing a premise or candidate output claim."""

    claim_id: str
    statement: str
    epistemic_role: str = "supported_claim"
    inferential_mode: str = "descriptive"
    scope: str = "unspecified"
    epistemic_state: str = "known_claim"
    uncertainty_level: str = "certain"
    conflict_state: str = "none"
    evidence_refs: Tuple[str, ...] = ()
    declared_as_fact: bool = True
    verified: bool = True

    def validate(self) -> List[str]:
        errs: List[str] = []
        if not self.claim_id.strip():
            errs.append("claim_id must be non-empty")
        if self.epistemic_role not in EPISSTEMIC_ROLES:
            errs.append(f"invalid epistemic_role: {self.epistemic_role!r}")
        if self.inferential_mode not in INFERENTIAL_MODES:
            errs.append(f"invalid inferential_mode: {self.inferential_mode!r}")
        if self.scope not in SCOPE_DOMAIN_OF:
            errs.append(f"unknown scope: {self.scope!r}")
        if self.epistemic_state not in EPISTEMIC_STATES:
            errs.append(f"invalid epistemic_state: {self.epistemic_state!r}")
        if self.uncertainty_level not in UNCERTAINTY_LEVELS:
            errs.append(f"invalid uncertainty_level: {self.uncertainty_level!r}")
        if self.conflict_state not in CONFLICT_STATES:
            errs.append(f"invalid conflict_state: {self.conflict_state!r}")
        if self.epistemic_state == "unknown" and self.uncertainty_level != "not_applicable":
            errs.append("epistemic_state='unknown' requires uncertainty_level='not_applicable'")
        return errs


@dataclass(frozen=True)
class AssumptionRecord:
    """Explicit assumption attached to a transition (no implicit prose guessing)."""

    assumption_id: str
    description: str
    verified: bool = False
    disclosed_as_fact: bool = False


@dataclass(frozen=True)
class InferenceRuleSpec:
    """Explicit specification of an allowed inference rule and its preconditions."""

    rule_id: str
    allowed_input_modes: Tuple[str, ...]
    output_mode: str
    required_preconditions: Tuple[str, ...] = ()
    allows_scope_bridge: Tuple[Tuple[str, str], ...] = ()  # ((from_scope, to_scope), ...)


@dataclass(frozen=True)
class AuthorityContext:
    """Orthogonal decision authority (`DecisionPermission = EpistemicValidity ∧ AuthorityValidity`)."""

    authority_state: str = "unspecified"
    action_scope: str = ""
    granted_scopes: Tuple[str, ...] = ()

    def validate(self) -> List[str]:
        errs: List[str] = []
        if self.authority_state not in AUTHORITY_STATES:
            errs.append(f"invalid authority_state: {self.authority_state!r}")
        return errs


@dataclass(frozen=True)
class EpistemicTransition:
    """Unit of EBI inspection: one single reasoning/claim/decision transition."""

    transition_id: str
    boundary_level: str  # "claim" | "inference" | "decision"
    input_claims: Tuple[EpistemicClaim, ...]
    output_claim: EpistemicClaim
    rule: Optional[InferenceRuleSpec] = None
    assumptions: Tuple[AssumptionRecord, ...] = ()
    bridging_evidence_verified: bool = False
    authority: Optional[AuthorityContext] = None
    order_sensitive: bool = True  # Explicit semantics for replay_hash normalization!
    dependency_refs: Tuple[str, ...] = ()  # Causal upstream transition IDs for chain eval
    metadata: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class EvaluationResult:
    """Immutable EBI verdict with separate Epistemic and Authority outcomes."""

    ebi_version: str
    transition_id: str
    boundary_level: str
    epistemic_verdict: str       # PERMITTED | RESTRICTED | PROHIBITED | UNDETERMINED
    authority_verdict: str       # authorized | unauthorized | unspecified | not_required
    decision_verdict: str        # Final combined verdict for the transition
    violations: Tuple[str, ...]
    restrictions: Tuple[str, ...]
    undetermined_reasons: Tuple[str, ...]
    effective_scope_meet: Optional[str]
    order_sensitive: bool
    replay_hash: str
    non_load_bearing_assumptions: Tuple[str, ...] = ()


@dataclass(frozen=True)
class ChainNodeResult:
    """Per-node result inside a dependency-graph `evaluate_transition_chain()` run."""

    transition_id: str
    local_result: EvaluationResult
    chain_status: str  # DIRECT_VIOLATION | UPSTREAM_INVALID_DEPENDENCY | DEPENDENCY_CYCLE | MISSING_DEPENDENCY | INDEPENDENT_TRANSITION
    effective_epistemic_verdict: str
    effective_decision_verdict: str
    invalid_upstream_refs: Tuple[str, ...]


@dataclass(frozen=True)
class ChainEvaluationResult:
    """Immutable dependency-graph evaluation across multiple `EpistemicTransition` nodes."""

    ebi_version: str
    chain_verdict: str
    cycle_detected: bool
    cycle_node_ids: Tuple[str, ...]
    nodes: Tuple[ChainNodeResult, ...]
    chain_replay_hash: str