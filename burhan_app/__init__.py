"""Azwaj Pairing Protocol (APP) v0.1.0."""

from .models import ComponentSpec, PairingDecision
from .protocol import (
    clip_unit,
    complementarity_score,
    compute_generativity,
    discover_complement,
    evaluate_pairing,
    is_valid_complement,
)

__version__ = "0.1.0"

__all__ = [
    "ComponentSpec",
    "PairingDecision",
    "clip_unit",
    "complementarity_score",
    "compute_generativity",
    "discover_complement",
    "evaluate_pairing",
    "is_valid_complement",
]
