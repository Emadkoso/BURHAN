"""GATE v0.1 — Deterministic Enforcement Gate sitting above Warrant, EBI, and UDT.

Keeps `burhan_warrant`, `ebi_v01`, and `udt_v01` completely untouched and pure.
Supports reversible switching between `shadow` (observe & log only) and
`enforce` (hard execution blocking).
"""

from gate_v01.policy import (
    GATE_VERSION,
    GATE_MODES,
    GATE_OUTCOMES,
    GatePolicy,
    GateDecision,
    DecisionBlockedError,
)
from gate_v01.warrant_adapter import evaluate_and_log_warrant
from gate_v01.gate import EnforcementGate

__all__ = [
    "GATE_VERSION",
    "GATE_MODES",
    "GATE_OUTCOMES",
    "GatePolicy",
    "GateDecision",
    "DecisionBlockedError",
    "evaluate_and_log_warrant",
    "EnforcementGate",
]
