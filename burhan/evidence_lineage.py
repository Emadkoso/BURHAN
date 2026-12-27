"""Verified evidence-lineage ingestion into the shared TII relationship graph.

This adapter consumes only lineage fields covered by a successful evidence
registry verification report. It establishes declared dependency edges; it
does not discover unstated relationships or validate the truth/authority of
the underlying claims.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence


@dataclass(frozen=True)
class LineageIngestionResult:
    """Auditable summary of accepted, explicitly declared lineage edges."""

    edges: tuple[Any, ...]
    verified_evidence_ids: tuple[str, ...]
    origin_to_evidence: Mapping[str, str]
    tainted_origins: tuple[str, ...]


def ingest_verified_evidence_lineage(
    kernel: Any,
    records: Sequence[Mapping[str, Any]],
    verification_report: Any,
    *,
    taint_origins: Mapping[str, str] | None = None,
) -> LineageIngestionResult:
    """Map signed origin_id/derived_from declarations to verified TII edges.

    `taint_origins` is an explicit host policy decision keyed by origin_id.
    A reason is never inferred from source_authority or model output. The
    registry signature authenticates the declared metadata, not its truth.
    """
    if not getattr(verification_report, "valid", False):
        raise ValueError("evidence registry verification must succeed before lineage ingestion")
    verified_ids_raw = getattr(verification_report, "verified_ids", None)
    if not isinstance(verified_ids_raw, (tuple, list, set, frozenset)):
        raise ValueError("verification report has no usable verified_ids")
    verified_ids = set()
    for evidence_id in verified_ids_raw:
        if not isinstance(evidence_id, str) or not evidence_id.strip():
            raise ValueError("verification report contains an invalid evidence ID")
        if evidence_id in verified_ids:
            raise ValueError("verification report contains duplicate evidence IDs")
        verified_ids.add(evidence_id)
    if not isinstance(records, (list, tuple)):
        raise TypeError("records must be a list or tuple of evidence mappings")

    by_evidence_id: dict[str, Mapping[str, Any]] = {}
    for record in records:
        if not isinstance(record, Mapping):
            raise ValueError("every evidence record must be a mapping")
        evidence_id = record.get("evidence_id")
        if not isinstance(evidence_id, str) or not evidence_id.strip():
            raise ValueError("every evidence record requires a non-empty evidence_id")
        if evidence_id in by_evidence_id:
            raise ValueError("duplicate evidence_id: " + evidence_id)
        by_evidence_id[evidence_id] = record

    missing = verified_ids - set(by_evidence_id)
    if missing:
        raise ValueError("verified evidence records missing: " + ",".join(sorted(missing)))

    # Only records actually covered by the verification report may participate.
    verified_records = {
        evidence_id: by_evidence_id[evidence_id] for evidence_id in verified_ids
    }
    origins: dict[str, str] = {}
    for evidence_id, record in verified_records.items():
        origin_id = record.get("origin_id")
        if origin_id is None:
            continue
        if not isinstance(origin_id, str) or not origin_id.strip():
            raise ValueError("origin_id must be non-empty text when supplied")
        if origin_id in origins:
            raise ValueError("ambiguous duplicate origin_id: " + origin_id)
        origins[origin_id] = evidence_id

    adjacency: dict[str, list[str]] = {item: [] for item in verified_ids}
    declared_edges: list[tuple[str, str]] = []
    for evidence_id, record in verified_records.items():
        parent_origin = record.get("derived_from")
        if parent_origin is None:
            continue
        if not isinstance(parent_origin, str) or not parent_origin.strip():
            raise ValueError("derived_from must be non-empty text when supplied")
        parent_evidence_id = origins.get(parent_origin)
        if parent_evidence_id is None:
            raise ValueError("derived_from references an unverified or unknown origin: " + parent_origin)
        if parent_evidence_id == evidence_id:
            raise ValueError("self-referential evidence lineage is not allowed")
        adjacency[parent_evidence_id].append(evidence_id)
        declared_edges.append((parent_evidence_id, evidence_id))

    # Reject cycles before mutating TII.
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str) -> None:
        if node in visiting:
            raise ValueError("cyclic evidence lineage is not allowed")
        if node in visited:
            return
        visiting.add(node)
        for child in adjacency[node]:
            visit(child)
        visiting.remove(node)
        visited.add(node)

    for evidence_id in sorted(adjacency):
        visit(evidence_id)

    if taint_origins is None:
        taint_origins = {}
    if not isinstance(taint_origins, Mapping):
        raise TypeError("taint_origins must be a mapping of origin IDs to host-authored reasons")
    taint_plan: list[tuple[str, str]] = []
    for origin_id, reason in taint_origins.items():
        evidence_id = origins.get(origin_id)
        if evidence_id is None:
            raise ValueError("taint origin is not a verified origin_id: " + str(origin_id))
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("host taint reason must be non-empty text")
        taint_plan.append((evidence_id, reason))

    # All structural validation completes before the first TII mutation.
    if not hasattr(kernel, "tii") or not hasattr(kernel.tii, "connect"):
        raise TypeError("kernel must expose a TII engine with connect()")
    edges = []
    for parent_id, child_id in declared_edges:
        edges.append(kernel.tii.connect(
            source_id=parent_id,
            relation_type="depends_on",
            target_id=child_id,
            confidence=1.0,
            verified=True,
        ))
    for evidence_id, reason in taint_plan:
        marker = getattr(kernel, "_mark_dependency_taint", None)
        if not callable(marker):
            raise TypeError("kernel does not expose dependency-taint propagation")
        marker(evidence_id, reason)

    return LineageIngestionResult(
        edges=tuple(edges),
        verified_evidence_ids=tuple(sorted(verified_ids)),
        origin_to_evidence=dict(origins),
        tainted_origins=tuple(sorted(origin_id for origin_id, _ in taint_origins.items())),
    )
