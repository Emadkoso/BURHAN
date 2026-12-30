"""Typed data models for APP."""

from dataclasses import dataclass, field
from typing import FrozenSet, Tuple


@dataclass(frozen=True)
class ComponentSpec:
    component_id: str
    interface_signature: str
    failure_modes: FrozenSet[str] = field(default_factory=frozenset)
    covered_failure_modes: FrozenSet[str] = field(default_factory=frozenset)
    role: str = "component"
    metadata: dict = field(default_factory=dict, compare=False, hash=False)

    def __post_init__(self):
        object.__setattr__(self, "failure_modes", frozenset(self.failure_modes))
        object.__setattr__(
            self, "covered_failure_modes", frozenset(self.covered_failure_modes)
        )
        if not isinstance(self.component_id, str) or not self.component_id.strip():
            raise ValueError("component_id must be a non-empty string")
        if not isinstance(self.interface_signature, str):
            raise TypeError("interface_signature must be a string")


@dataclass(frozen=True)
class PairingDecision:
    state: str
    entity_id: str
    complement_id: str = None
    score: float = 0.0
    generativity: float = 0.0
    imbalance_cost: float = 0.0
    reason_codes: Tuple[str, ...] = ()

    def __post_init__(self):
        if self.state not in {"PAIRED", "IMBALANCED", "UNPAIRED_HOLD"}:
            raise ValueError("invalid pairing state")
        object.__setattr__(self, "reason_codes", tuple(self.reason_codes))
