"""Agent file-content verifier for successful tool-result evidence."""
from __future__ import annotations

from collections.abc import Mapping

from .types import Claim, EvidenceBundle, TruthVerdict
from .verifier import TruthVerifier


class AgentTruthVerifier(TruthVerifier):
    """Compare file-content claims with the latest successful tool result."""

    TRUE_THRESHOLD = 0.75

    def supports_claim_type(self, claim_type: str) -> bool:
        return claim_type == "file_content"

    def verify(self, claim: Claim, evidence: EvidenceBundle) -> TruthVerdict:
        if not self.supports_claim_type(claim.claim_type) or evidence.domain != "agent":
            return TruthVerdict.UNKNOWN
        expected = claim.content
        if not isinstance(expected, Mapping):
            return TruthVerdict.UNKNOWN
        if not isinstance(expected.get("file"), str) or not isinstance(expected.get("content"), str):
            return TruthVerdict.UNKNOWN
        if not evidence.evidence:
            return TruthVerdict.UNKNOWN

        latest = max(evidence.evidence, key=lambda item: item.observation["observed_sequence"])
        observation = latest.observation
        if observation.get("source_kind") != "TOOL":
            return TruthVerdict.UNKNOWN
        if latest.confidence is None or latest.confidence < self.TRUE_THRESHOLD:
            return TruthVerdict.UNKNOWN

        actual = latest.content
        if not isinstance(actual, Mapping):
            return TruthVerdict.UNKNOWN
        if "status" in actual:
            if actual.get("status") != "success":
                return TruthVerdict.UNKNOWN
            actual = actual.get("result")
        if not isinstance(actual, Mapping):
            return TruthVerdict.UNKNOWN
        if not isinstance(actual.get("file"), str) or not isinstance(actual.get("content"), str):
            return TruthVerdict.UNKNOWN
        return TruthVerdict.TRUE if (
            actual["file"] == expected["file"] and actual["content"] == expected["content"]
        ) else TruthVerdict.FALSE
