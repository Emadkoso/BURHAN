"""Truth Verifier contracts with domain-specific adapter implementations."""
from .types import Claim, Evidence, EvidenceBundle, TruthVerdict
from .verifier import TruthVerifier
from .npc import NPCTruthVerifier
from .agent import AgentTruthVerifier
from .robot import RobotTruthVerifier

__all__ = [
    "TruthVerifier",
    "NPCTruthVerifier",
    "AgentTruthVerifier",
    "RobotTruthVerifier",
    "TruthVerdict",
    "EvidenceBundle",
    "Evidence",
    "Claim",
]
