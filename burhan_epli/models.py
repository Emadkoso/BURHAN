"""Typed public models for the EPLI prototype."""
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional


@dataclass(frozen=True)
class SourceDescriptor:
    source_id: str
    source_event_id: Optional[str] = None
    source_uri: Optional[str] = None
    source_version: Optional[str] = None
    authentication_state: str = "UNKNOWN"
    authentication_ref: Optional[str] = None

    def __post_init__(self):
        if not self.source_id or not self.source_id.strip():
            raise ValueError("source_id is required")
        if self.authentication_state not in {"UNKNOWN", "VERIFIED", "UNVERIFIED", "REJECTED"}:
            raise ValueError("unsupported authentication_state")


@dataclass(frozen=True)
class EnvelopeReceipt:
    envelope_id: str
    content_sha256: str
    size_bytes: int
    state: str
    manifest_sha256: str


@dataclass(frozen=True)
class EnvelopeVerification:
    envelope_id: str
    status: str
    raw_hash_valid: Optional[bool]
    manifest_checksum_valid: Optional[bool]
    source_authentication_state: str
    details: tuple = field(default_factory=tuple)


@dataclass(frozen=True)
class ExtractionResult:
    envelope_id: str
    status: str
    spans: tuple
    extractor_id: str
    extractor_version: str


@dataclass(frozen=True)
class RestoreReceipt:
    envelope_id: str
    destination: str
    content_sha256: str
    size_bytes: int
    restored: bool


@dataclass(frozen=True)
class ArchiveReceipt:
    envelope_id: str
    archive_path: str
    content_sha256: str
    verified: bool


@dataclass(frozen=True)
class BenchmarkResult:
    dataset_id: str
    baseline: Mapping[str, Any]
    epli: Mapping[str, Any]
    deltas: Mapping[str, Any]
