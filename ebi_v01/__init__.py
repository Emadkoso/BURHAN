"""EBI v0.1 — Epistemic Boundary Integrity (Standalone Reference Package).

Zero external dependencies, zero LLM calls, completely independent of BURHAN/Warrant.
"""

from .engine import evaluate_transition, evaluate_transition_chain, verify_replay_hash
from .spec import (
    AuthorityContext,
    EBI_VERSION,
    EpistemicClaim,
    EpistemicTransition,
    EvaluationResult,
    InferenceRuleSpec,
    SCOPE_DOMAIN_OF,
    scope_contains,
    scope_meet,
)

__all__ = [
    "EBI_VERSION",
    "AuthorityContext",
    "EpistemicClaim",
    "EpistemicTransition",
    "EvaluationResult",
    "InferenceRuleSpec",
    "SCOPE_DOMAIN_OF",
    "evaluate_transition",
    "evaluate_transition_chain",
    "scope_contains",
    "scope_meet",
    "verify_replay_hash",
]
