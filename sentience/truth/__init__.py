"""Truth Verifier contracts; domain-specific verification logic is provided by adapters."""
from .types import Claim, Evidence, EvidenceBundle, TruthVerdict
from .verifier import TruthVerifier
from .npc import NPCTruthVerifier

__all__ = [
    "TruthVerifier",
    "NPCTruthVerifier",
    "TruthVerdict",
    "EvidenceBundle",
    "Evidence",
    "Claim",
]
