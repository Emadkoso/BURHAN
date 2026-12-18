"""NPC grid-state verifier using the latest supplied visible-cell observation.

This adapter assesses evidence only. It does not consult source trust or
Covenant provenance verdicts.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Tuple

from .types import Claim, EvidenceBundle, TruthVerdict
from .verifier import TruthVerifier


class NPCTruthVerifier(TruthVerifier):
    """Assess cell_state claims against the newest observation in a bundle."""

    TRUE_THRESHOLD = 0.75

    def supports_claim_type(self, claim_type: str) -> bool:
        return claim_type == "cell_state"

    @staticmethod
    def _cell_key(cell: Any) -> Tuple[int, int]:
        if not isinstance(cell, (list, tuple)) or len(cell) != 2:
            raise ValueError("cell must be a two-coordinate sequence")
        x, y = cell
        if isinstance(x, bool) or isinstance(y, bool) or not isinstance(x, int) or not isinstance(y, int):
            raise ValueError("cell coordinates must be integers")
        return x, y

    @classmethod
    def _visible_cells(cls, content: Any) -> Mapping:
        if not isinstance(content, Mapping):
            return {}
        visible = content.get("visible_cells", {})
        if isinstance(visible, Mapping):
            return visible
        if isinstance(visible, (list, tuple)):
            result = {}
            for item in visible:
                if isinstance(item, Mapping) and "cell" in item and "state" in item:
                    result[tuple(item["cell"])] = item["state"]
            return result
        return {}

    def verify(self, claim: Claim, evidence: EvidenceBundle) -> TruthVerdict:
        """Verify against the unique latest sequence; any top-sequence tie returns UNKNOWN.

        A repeated observed_sequence is ambiguous under the adapter contract.
        This remains UNKNOWN even when tied observations contain identical data.
        """
        if not self.supports_claim_type(claim.claim_type) or evidence.domain != "npc":
            return TruthVerdict.UNKNOWN
        if not isinstance(claim.content, Mapping):
            return TruthVerdict.UNKNOWN
        try:
            cell = self._cell_key(claim.content.get("cell"))
        except (TypeError, ValueError):
            return TruthVerdict.UNKNOWN
        expected = claim.content.get("state")
        if not isinstance(expected, str) or not expected:
            return TruthVerdict.UNKNOWN
        if not evidence.evidence:
            return TruthVerdict.UNKNOWN

        # Never fall back to an older observation when the newest one omits
        # the cell: the old visibility may no longer describe the current view.
        max_sequence = max(
            item.observation["observed_sequence"] for item in evidence.evidence
        )
        latest_candidates = [
            item for item in evidence.evidence
            if item.observation["observed_sequence"] == max_sequence
        ]
        # Equal sequence numbers do not establish an ordering. If more than
        # one observation occupies the newest sequence, do not choose one
        # arbitrarily: the evidence is ambiguous and the verdict is UNKNOWN.
        if len(latest_candidates) != 1:
            return TruthVerdict.UNKNOWN
        latest = latest_candidates[0]
        confidence = latest.confidence
        if confidence is None or confidence < self.TRUE_THRESHOLD:
            return TruthVerdict.UNKNOWN

        visible = self._visible_cells(latest.content)
        actual = visible.get(cell)
        if actual is None:
            actual = visible.get("%d,%d" % cell)
        if actual is None:
            return TruthVerdict.UNKNOWN
        return TruthVerdict.TRUE if actual == expected else TruthVerdict.FALSE
