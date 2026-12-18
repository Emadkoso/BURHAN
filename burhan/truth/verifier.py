"""Abstract contract for domain-specific Truth Verifier implementations."""
from __future__ import annotations

from abc import ABC, abstractmethod

from .types import Claim, EvidenceBundle, TruthVerdict


class TruthVerifier(ABC):
    """Interface only: domain verifiers own all evidence interpretation."""

    @abstractmethod
    def verify(self, claim: Claim, evidence: EvidenceBundle) -> TruthVerdict:
        """Assess whether supplied evidence supports or contradicts a claim."""
        raise NotImplementedError

    @abstractmethod
    def supports_claim_type(self, claim_type: str) -> bool:
        """Return whether this verifier handles the supplied claim type."""
        raise NotImplementedError
