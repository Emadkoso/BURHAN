"""Evidence-aware knowledge contracts. These types do not assert objective truth."""
from dataclasses import dataclass
from typing import Optional, Tuple


EPISTEMIC_STATUSES = (
    "UNKNOWN", "UNVERIFIED", "SUPPORTED",
    "CONTRADICTED", "VERIFIED", "SUPERSEDED",
)


@dataclass(frozen=True)
class KnowledgeStateUnit:
    unit_id: str
    subject: str
    predicate: str
    object_value: str
    epistemic_status: str = "UNVERIFIED"
    valid_from: Optional[str] = None
    valid_until: Optional[str] = None
    observed_at: Optional[str] = None
    provenance_refs: Tuple[str, ...] = ()
    supporting_evidence: Tuple[str, ...] = ()
    contradicting_evidence: Tuple[str, ...] = ()
    dependency_refs: Tuple[str, ...] = ()
    revision_of: Optional[str] = None
    scope: Optional[str] = None

    def __post_init__(self):
        for name in ("unit_id", "subject", "predicate", "object_value"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(name + " must be a non-empty string")
        if self.epistemic_status not in EPISTEMIC_STATUSES:
            raise ValueError("unsupported epistemic_status")
        for name in (
            "provenance_refs", "supporting_evidence",
            "contradicting_evidence", "dependency_refs",
        ):
            values = getattr(self, name)
            if not isinstance(values, tuple):
                raise TypeError(name + " must be a tuple")
            if any(not isinstance(item, str) or not item.strip() for item in values):
                raise ValueError(name + " entries must be non-empty strings")
        if self.valid_from and self.valid_until and self.valid_until < self.valid_from:
            raise ValueError("valid_until must not precede valid_from")
        if self.epistemic_status == "VERIFIED" and not (
            self.provenance_refs and self.supporting_evidence
        ):
            raise ValueError("VERIFIED requires provenance and supporting evidence")
