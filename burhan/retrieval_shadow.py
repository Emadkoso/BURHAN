"""Offline, non-persistent shadow comparison for legacy retrieval and ERK.

Callbacks are injected by the host. This module never changes the production
answer, writes memory, persists reports, or logs retrieved fact values.
"""
from __future__ import annotations

from collections import Counter
from typing import Any, Callable, Dict, Iterable, Mapping, Optional


def _summary(payload: Any) -> Dict[str, Any]:
    if not isinstance(payload, Mapping):
        return {"status": "INVALID", "identity": (), "reason": "non_mapping_result"}
    status = str(payload.get("status", "UNKNOWN")).upper()
    identity = []
    fact = payload.get("fact")
    if isinstance(fact, Mapping):
        node_id = fact.get("evidence_node_id") or fact.get("id")
        if node_id is not None:
            identity.append(str(node_id))
    candidate = payload.get("candidate")
    if isinstance(candidate, Mapping):
        candidate_id = candidate.get("id")
        if candidate_id is not None:
            identity.append(str(candidate_id))
    for item in payload.get("items", ()) if isinstance(payload.get("items", ()), (list, tuple)) else ():
        if isinstance(item, Mapping):
            item_id = item.get("id") or item.get("event_id") or item.get("evidence_node_id")
            if item_id is not None:
                identity.append(str(item_id))
    return {
        "status": status,
        "identity": tuple(sorted(set(identity))),
        "reason": str(payload.get("reason", ""))[:160],
    }


class RetrievalShadowComparator:
    """Run both retrieval paths and return an in-memory, value-redacted diff."""

    def __init__(
        self,
        *,
        legacy_retriever: Callable[[str, Optional[Mapping[str, Any]]], Any],
        erk_retriever: Callable[[str, Optional[Mapping[str, Any]]], Any],
    ) -> None:
        if not callable(legacy_retriever) or not callable(erk_retriever):
            raise TypeError("both retrievers must be callable")
        self.legacy_retriever = legacy_retriever
        self.erk_retriever = erk_retriever

    def compare(self, query: str, context: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be non-empty text")
        if context is not None and not isinstance(context, Mapping):
            raise TypeError("context must be a mapping")
        # Each callback gets its own shallow context copy to avoid accidental
        # cross-path mutation through the top-level mapping.
        legacy = self._run(self.legacy_retriever, query, context)
        erk = self._run(self.erk_retriever, query, context)
        if legacy.get("error") or erk.get("error"):
            classification = "ERROR"
        elif legacy["status"] == erk["status"] and legacy["identity"] == erk["identity"]:
            classification = "AGREEMENT"
        elif legacy["status"] == "FOUND" and erk["status"] != "FOUND":
            classification = "LEGACY_ONLY"
        elif erk["status"] == "FOUND" and legacy["status"] != "FOUND":
            classification = "ERK_ONLY"
        else:
            classification = "DISAGREEMENT"
        return {
            "query": query,
            "classification": classification,
            "legacy": legacy,
            "erk": erk,
            "production_result": "UNCHANGED",
            "memory_written": False,
            "persistent_logging": False,
        }

    @staticmethod
    def _run(callback, query, context):
        try:
            return _summary(callback(query, None if context is None else dict(context)))
        except Exception as exc:
            return {
                "status": "ERROR",
                "identity": (),
                "reason": "retriever_exception",
                "error": type(exc).__name__,
            }


def summarize_shadow_reports(reports: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    """Aggregate classifications without retaining query text or fact values."""
    counts = Counter()
    total = 0
    for report in reports:
        if not isinstance(report, Mapping):
            continue
        classification = str(report.get("classification", "INVALID")).upper()
        counts[classification] += 1
        total += 1
    return {
        "total": total,
        "classifications": dict(sorted(counts.items())),
        "agreement_rate": (counts["AGREEMENT"] / total) if total else None,
        "persistent_logging": False,
    }


__all__ = ["RetrievalShadowComparator", "summarize_shadow_reports"]
