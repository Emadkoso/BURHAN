"""Causal claims with explicit identification assumptions and evidence boundaries."""
from dataclasses import dataclass
from typing import Tuple


CAUSAL_STATUSES = (
    "PROPOSED", "TESTABLE", "SUPPORTED_UNDER_ASSUMPTIONS",
    "REFUTED", "INCONCLUSIVE",
)
IDENTIFICATION_STRATEGIES = (
    "NONE", "RANDOMIZED_EXPERIMENT", "NATURAL_EXPERIMENT",
    "QUASI_EXPERIMENT", "OBSERVATIONAL_ADJUSTMENT", "MECHANISTIC",
)


@dataclass(frozen=True)
class CausalIdentification:
    strategy: str = "NONE"
    design_ref: str = ""
    temporal_precedence: bool = False
    evidence_refs: Tuple[str, ...] = ()
    assumptions: Tuple[str, ...] = ()
    limitations: Tuple[str, ...] = ()
    adjusted_confounders: Tuple[str, ...] = ()
    scope: str = ""

    def __post_init__(self):
        if self.strategy not in IDENTIFICATION_STRATEGIES:
            raise ValueError("unsupported identification strategy")
        if not isinstance(self.temporal_precedence, bool):
            raise TypeError("temporal_precedence must be bool")
        for name in ("evidence_refs", "assumptions", "limitations", "adjusted_confounders"):
            values = getattr(self, name)
            if not isinstance(values, tuple):
                raise TypeError(name + " must be a tuple")
            if any(not isinstance(value, str) or not value.strip() for value in values):
                raise ValueError(name + " entries must be non-empty strings")
            if len(values) != len(set(values)):
                raise ValueError(name + " entries must be unique")
        for name in ("design_ref", "scope"):
            if not isinstance(getattr(self, name), str):
                raise TypeError(name + " must be a string")


@dataclass(frozen=True)
class CausalLink:
    link_id: str
    cause_entity_id: str
    effect_entity_id: str
    proposition: str
    status: str = "PROPOSED"
    identification: CausalIdentification = CausalIdentification()
    supporting_evidence: Tuple[str, ...] = ()
    contradicting_evidence: Tuple[str, ...] = ()
    mechanism_ref: str = ""

    def __post_init__(self):
        for name in ("link_id", "cause_entity_id", "effect_entity_id", "proposition"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(name + " must be a non-empty string")
        if self.cause_entity_id == self.effect_entity_id:
            raise ValueError("cause and effect must be distinct entities")
        if self.status not in CAUSAL_STATUSES:
            raise ValueError("unsupported causal status")
        if not isinstance(self.identification, CausalIdentification):
            raise TypeError("identification must be CausalIdentification")
        for name in ("supporting_evidence", "contradicting_evidence"):
            values = getattr(self, name)
            if not isinstance(values, tuple):
                raise TypeError(name + " must be a tuple")
            if any(not isinstance(value, str) or not value.strip() for value in values):
                raise ValueError(name + " entries must be non-empty strings")
            if len(values) != len(set(values)):
                raise ValueError(name + " entries must be unique")
        if not isinstance(self.mechanism_ref, str):
            raise TypeError("mechanism_ref must be a string")
        if self.status == "SUPPORTED_UNDER_ASSUMPTIONS":
            item = self.identification
            required = (
                item.strategy != "NONE",
                bool(item.design_ref.strip()),
                item.temporal_precedence,
                bool(item.evidence_refs),
                bool(item.assumptions),
                bool(item.limitations),
                bool(item.scope.strip()),
                bool(self.supporting_evidence),
            )
            if not all(required):
                raise ValueError(
                    "causal support requires a design, temporal precedence, "
                    "evidence, assumptions, limitations, scope, and supporting evidence"
                )
            if set(item.evidence_refs).isdisjoint(self.supporting_evidence):
                raise ValueError("identification evidence must overlap supporting evidence")
