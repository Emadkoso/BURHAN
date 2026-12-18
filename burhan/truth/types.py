"""Shared data contracts for the Discovery-first Truth Verifier.

Evidence deliberately wraps a Covenant observation record instead of defining
a second, competing observation schema. The wrapped record remains the
canonical source for observation identity, source, content and confidence.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping, Optional, Sequence, Tuple


SUPPORTED_DOMAINS = frozenset({"npc", "agent", "robot"})


class TruthVerdict(Enum):
    """Evidence assessment result; not an assertion of absolute reality."""

    TRUE = "TRUE"
    FALSE = "FALSE"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class Claim:
    """A typed statement to be assessed against supplied evidence."""

    content: Any
    claim_type: str
    source_id: str

    def __post_init__(self) -> None:
        if isinstance(self.content, str):
            if not self.content.strip():
                raise ValueError("content must not be empty")
            object.__setattr__(self, "content", self.content.strip())
        elif not isinstance(self.content, Mapping) or not self.content:
            raise ValueError("content must be a non-empty string or mapping")
        for field_name in ("claim_type", "source_id"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("%s must be a non-empty string" % field_name)
            object.__setattr__(self, field_name, value.strip())


@dataclass(frozen=True, init=False)
class Evidence:
    """A lightweight interpretation wrapper around one Covenant observation.

    The wrapped observation is the canonical record. Convenience properties
    expose its fields without copying them into a parallel evidence schema.
    """

    observation: Mapping[str, Any]
    interpretation: str

    def __init__(
        self,
        observation: Mapping[str, Any],
        interpretation: str = "",
    ) -> None:
        if not isinstance(observation, Mapping):
            raise TypeError("observation must be a Covenant observation mapping")
        required = ("observation_id", "source_id", "content", "observed_sequence")
        missing = [key for key in required if key not in observation]
        if missing:
            raise ValueError(
                "observation is missing Covenant fields: %s" % ", ".join(missing)
            )
        if not isinstance(observation["observation_id"], str) or not observation["observation_id"].strip():
            raise ValueError("observation_id must be a non-empty string")
        if not isinstance(observation["source_id"], str) or not observation["source_id"].strip():
            raise ValueError("source_id must be a non-empty string")
        if not isinstance(interpretation, str):
            raise TypeError("interpretation must be a string")
        confidence = observation.get("declared_confidence")
        if confidence is not None:
            if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
                raise TypeError("declared_confidence must be numeric or None")
            if not 0.0 <= float(confidence) <= 1.0:
                raise ValueError("declared_confidence must be in [0, 1]")
        object.__setattr__(self, "observation", deepcopy(dict(observation)))
        object.__setattr__(self, "interpretation", interpretation)

    @property
    def id(self) -> str:
        return self.observation["observation_id"]

    @property
    def source_id(self) -> str:
        return self.observation["source_id"]

    @property
    def content(self) -> Any:
        return self.observation["content"]

    @property
    def confidence(self) -> Optional[float]:
        value = self.observation.get("declared_confidence")
        return None if value is None else float(value)

    @property
    def timestamp(self) -> Optional[Any]:
        """Return a source timestamp if the canonical record supplies one.

        Covenant currently guarantees observed_sequence, not wall-clock time;
        this property therefore remains None unless a timestamp is present.
        """
        return self.observation.get("timestamp")


@dataclass(frozen=True)
class EvidenceBundle:
    """Evidence supplied by one domain adapter for one verifier invocation."""

    evidence: Tuple[Evidence, ...]
    domain: str
    adapter_id: str

    def __init__(self, evidence: Sequence[Evidence], domain: str, adapter_id: str) -> None:
        if not isinstance(domain, str) or domain not in SUPPORTED_DOMAINS:
            raise ValueError(
                "domain must be one of: %s" % ", ".join(sorted(SUPPORTED_DOMAINS))
            )
        if not isinstance(adapter_id, str) or not adapter_id.strip():
            raise ValueError("adapter_id must be a non-empty string")
        if isinstance(evidence, (str, bytes)):
            raise TypeError("evidence must be an iterable of Evidence objects")
        try:
            items = tuple(evidence)
        except TypeError as exc:
            raise TypeError("evidence must be an iterable of Evidence objects") from exc
        if any(not isinstance(item, Evidence) for item in items):
            raise TypeError("every evidence item must wrap a Covenant observation")
        for item in items:
            observation_domain = item.observation.get("domain")
            if observation_domain is not None and observation_domain != domain:
                raise ValueError("evidence observation domain does not match bundle domain")
        object.__setattr__(self, "evidence", items)
        object.__setattr__(self, "domain", domain)
        object.__setattr__(self, "adapter_id", adapter_id.strip())
