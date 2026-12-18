"""Robot multi-sensor evidence verifier.

Each Covenant observation carries a per-observation declared_confidence and a
normalized semantic reading in its content. Sensor fusion is deliberately not
performed here: all relevant readings are checked, and credible disagreement
returns UNKNOWN rather than being outvoted.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Optional, Tuple, Union

from .types import Claim, EvidenceBundle, TruthVerdict
from .verifier import TruthVerifier


class RobotTruthVerifier(TruthVerifier):
    """Assess cell occupancy claims against multiple independent readings."""

    TRUE_THRESHOLD = 0.75
    CLAIM_TYPES = frozenset({"cell_state", "obstacle_present"})

    def supports_claim_type(self, claim_type: str) -> bool:
        return claim_type in self.CLAIM_TYPES

    @staticmethod
    def _cell(value: Any) -> Optional[Tuple[int, int]]:
        if not isinstance(value, (tuple, list)) or len(value) != 2:
            return None
        x, y = value
        if isinstance(x, bool) or isinstance(y, bool):
            return None
        if not isinstance(x, int) or not isinstance(y, int):
            return None
        return x, y

    @classmethod
    def _reading(cls, content: Any, target: Tuple[int, int]) -> Optional[Union[bool, str]]:
        if not isinstance(content, Mapping):
            return None
        readings = content.get("cells")
        candidates = readings if isinstance(readings, (tuple, list)) else (content,)
        for item in candidates:
            if not isinstance(item, Mapping):
                continue
            cell = cls._cell(item.get("cell"))
            if cell is None and "x" in item and "y" in item:
                cell = cls._cell((item.get("x"), item.get("y")))
            if cell != target:
                continue
            if "state" in item and isinstance(item["state"], str):
                return item["state"]
            if isinstance(item.get("obstacle_present"), bool):
                return item["obstacle_present"]
        return None

    @staticmethod
    def _supports(claim: Claim, reading: Union[bool, str]) -> Optional[bool]:
        if claim.claim_type == "cell_state":
            expected = claim.content.get("state")
            return reading == expected if isinstance(expected, str) and isinstance(reading, str) else None
        expected = claim.content.get("present")
        if not isinstance(expected, bool):
            return None
        if isinstance(reading, bool):
            return reading == expected
        if isinstance(reading, str) and reading in {"obstacle", "empty"}:
            return (reading == "obstacle") == expected
        return None

    def verify(self, claim: Claim, evidence: EvidenceBundle) -> TruthVerdict:
        if not self.supports_claim_type(claim.claim_type) or evidence.domain != "robot":
            return TruthVerdict.UNKNOWN
        if not isinstance(claim.content, Mapping):
            return TruthVerdict.UNKNOWN
        target = self._cell(claim.content.get("cell"))
        if target is None or not evidence.evidence:
            return TruthVerdict.UNKNOWN

        supporting = False
        contradicting = False
        relevant = 0
        for item in evidence.evidence:
            # EvidenceBundle is claim-scoped: every included item must use
            # the normalized cell-reading contract. IMU/odometry and other
            # modalities must be filtered by the domain adapter before bundling.
            if item.observation.get("content_type") != "robot.cell_reading.v1":
                return TruthVerdict.UNKNOWN
            reading = self._reading(item.content, target)
            if reading is None:
                return TruthVerdict.UNKNOWN
            relevant += 1
            confidence = item.confidence
            # A relevant but weak/uncalibrated reading cannot safely be
            # discarded: it may represent unresolved sensor disagreement.
            if confidence is None or confidence < self.TRUE_THRESHOLD:
                return TruthVerdict.UNKNOWN
            agrees = self._supports(claim, reading)
            if agrees is None:
                return TruthVerdict.UNKNOWN
            supporting = supporting or agrees
            contradicting = contradicting or not agrees

        if relevant == 0 or (supporting and contradicting):
            return TruthVerdict.UNKNOWN
        return TruthVerdict.TRUE if supporting else TruthVerdict.FALSE
