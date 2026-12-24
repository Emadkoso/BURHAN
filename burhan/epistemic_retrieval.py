"""Epistemic Retrieval Kernel (ERK).

A non-mutating orchestration layer that routes a compiled knowledge query to
one epistemic lane. It deliberately does not merge fact, episodic, evidence,
and reasoning candidates into one similarity-ranked list.

ERK is not a language model, truth oracle, or replacement for FactLifecycle,
TII, Isnad, Tabayyun, or AL-MIZAN. Query interpretation is supplied by an
explicit host resolver. Without one, only existing canonical fact patterns
are accepted; all other text abstains.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Mapping, Optional, Sequence, Tuple


INTENTS = {"direct_fact", "episodic", "evidence", "reasoning"}
TEMPORAL_SCOPES = {"current", "historical", "all", "unspecified"}
RESULT_STATUSES = {
    "FOUND", "NOT_FOUND", "UNKNOWN", "CONFLICT",
    "INSUFFICIENT_EVIDENCE", "AMBIGUOUS",
}


def _required_text(value: Any, name: str, limit: int = 512) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise ValueError("%s must be non-empty text up to %d characters" % (name, limit))
    return value.strip()


@dataclass(frozen=True)
class KnowledgeQuery:
    """A language-neutral, host-resolved request for one knowledge operation.

    The resolver may propose this structure, but its output is routing metadata,
    not evidence that the requested fact is true.
    """

    intent: str
    source_text: str
    entity: Optional[str] = None
    predicate: Optional[str] = None
    temporal_scope: str = "current"
    evidence_requirement: str = "traceable"
    resolution_status: str = "resolved"
    ambiguity: Tuple[str, ...] = ()
    parser_provenance: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.intent not in INTENTS:
            raise ValueError("unsupported knowledge query intent")
        _required_text(self.source_text, "source_text", 12000)
        if self.temporal_scope not in TEMPORAL_SCOPES:
            raise ValueError("unsupported temporal_scope")
        if self.resolution_status not in {"resolved", "ambiguous", "abstained"}:
            raise ValueError("invalid resolution_status")
        _required_text(self.evidence_requirement, "evidence_requirement", 128)
        if self.intent == "direct_fact" and self.resolution_status == "resolved":
            _required_text(self.entity, "entity", 128)
            _required_text(self.predicate, "predicate", 128)
        if any(not isinstance(item, str) or not item.strip() for item in self.ambiguity):
            raise ValueError("ambiguity entries must be non-empty strings")
        if not isinstance(self.parser_provenance, Mapping):
            raise TypeError("parser_provenance must be a mapping")

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any], source_text: str) -> "KnowledgeQuery":
        if not isinstance(value, Mapping):
            raise TypeError("query resolver must return a KnowledgeQuery or mapping")
        ambiguity = value.get("ambiguity", ())
        if not isinstance(ambiguity, (list, tuple)):
            raise TypeError("ambiguity must be a sequence")
        provenance = value.get("parser_provenance", {})
        if not isinstance(provenance, Mapping):
            raise TypeError("parser_provenance must be a mapping")
        return cls(
            intent=value.get("intent", ""),
            source_text=source_text,
            entity=value.get("entity"),
            predicate=value.get("predicate"),
            temporal_scope=value.get("temporal_scope", "current"),
            evidence_requirement=value.get("evidence_requirement", "traceable"),
            resolution_status=value.get("resolution_status", "resolved"),
            ambiguity=tuple(ambiguity),
            parser_provenance=dict(provenance),
        )


class KnowledgeQueryCompiler:
    """Compile text through a trusted host resolver; never guess semantic slots.

    resolver contract: resolver(text, context) -> KnowledgeQuery or mapping.
    The deterministic fallback recognizes only FACT_SCHEMA patterns already
    declared by FactLifecycle. It does not infer new aliases or identities.
    """

    def __init__(self, resolver: Optional[Callable[[str, Mapping[str, Any]], Any]] = None):
        if resolver is not None and not callable(resolver):
            raise TypeError("resolver must be callable")
        self.resolver = resolver

    def compile(self, text: str, context: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
        text = _required_text(text, "query text", 12000)
        if not isinstance(context, (Mapping, type(None))):
            raise TypeError("context must be a mapping")
        safe_context = dict(context or {})
        try:
            if self.resolver is not None:
                raw = self.resolver(text, safe_context)
                query = raw if isinstance(raw, KnowledgeQuery) else KnowledgeQuery.from_mapping(raw, text)
                if query.resolution_status != "resolved":
                    return {
                        "status": "AMBIGUOUS" if query.resolution_status == "ambiguous" else "UNKNOWN",
                        "query": query,
                        "reason": "query_resolution_did_not_resolve",
                    }
                return {"status": "FOUND", "query": query, "reason": "host_resolver"}
            from burhan.fact_lifecycle import extract_fact_query
            target = extract_fact_query(text)
            if target is None:
                return {
                    "status": "AMBIGUOUS",
                    "query": None,
                    "reason": "no_semantic_resolver_and_no_canonical_fact_pattern",
                }
            query = KnowledgeQuery(
                intent="direct_fact", source_text=text,
                entity=target[0], predicate=target[1],
                temporal_scope="current",
                parser_provenance={"resolver": "fact_schema_pattern", "confidence": None},
            )
            return {"status": "FOUND", "query": query, "reason": "canonical_fact_pattern"}
        except (TypeError, ValueError, KeyError) as exc:
            return {
                "status": "AMBIGUOUS",
                "query": None,
                "reason": "query_resolution_invalid:%s" % type(exc).__name__,
            }


class EpistemicRetrievalKernel:
    """Route a resolved query to one epistemic lane and issue a completeness certificate.

    Direct facts are read from FactLifecycle's temporal ledger. Their evidence
    is then passed to the existing host AL-MIZAN assessor as a single candidate,
    so unrelated episodic memories cannot reduce a fact's retrieval margin.
    Other lanes are explicit adapters and are never silently mixed together.
    """

    def __init__(
        self,
        *,
        fact_lifecycle: Any = None,
        memory: Any = None,
        answerability_assessor: Optional[Callable[[Sequence[Mapping[str, Any]]], Any]] = None,
        lane_retrievers: Optional[Mapping[str, Callable[[KnowledgeQuery], Mapping[str, Any]]]] = None,
        compiler: Optional[KnowledgeQueryCompiler] = None,
    ) -> None:
        self.fact_lifecycle = fact_lifecycle
        self.memory = memory
        if answerability_assessor is not None and not callable(answerability_assessor):
            raise TypeError("answerability_assessor must be callable")
        self.answerability_assessor = answerability_assessor
        self.lane_retrievers = dict(lane_retrievers or {})
        unknown = set(self.lane_retrievers) - {"episodic", "evidence", "reasoning"}
        if unknown:
            raise ValueError("unsupported lane retriever: %s" % sorted(unknown)[0])
        if any(not callable(fn) for fn in self.lane_retrievers.values()):
            raise TypeError("lane retrievers must be callable")
        self.compiler = compiler or KnowledgeQueryCompiler()

    def retrieve_text(self, text: str, context: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
        compiled = self.compiler.compile(text, context)
        if compiled["status"] != "FOUND":
            return self._result(
                compiled["status"], None, compiled["reason"],
                checked=[], unchecked=["knowledge_lanes"],
                complete=False,
            )
        return self.retrieve(compiled["query"])

    def retrieve(self, query: KnowledgeQuery) -> Dict[str, Any]:
        if not isinstance(query, KnowledgeQuery):
            raise TypeError("retrieve requires a resolved KnowledgeQuery")
        if query.resolution_status != "resolved":
            status = "AMBIGUOUS" if query.resolution_status == "ambiguous" else "UNKNOWN"
            return self._result(status, query, "query_not_resolved",
                                checked=[], unchecked=["knowledge_lanes"], complete=False)
        if query.intent == "direct_fact":
            return self._retrieve_fact(query)
        return self._retrieve_adapter_lane(query)

    def _retrieve_fact(self, query: KnowledgeQuery) -> Dict[str, Any]:
        if query.temporal_scope != "current":
            return self._result(
                "UNKNOWN", query, "temporal_scope_requires_history_adapter",
                checked=[], unchecked=["historical_fact_projection"], complete=False,
            )
        if self.fact_lifecycle is None or self.memory is None:
            return self._result(
                "UNKNOWN", query, "fact_lifecycle_or_memory_not_configured",
                checked=[], unchecked=["fact_lifecycle", "evidence_store"], complete=False,
            )
        ledger = getattr(self.fact_lifecycle, "ledger", None)
        ledger_query = getattr(ledger, "query", None)
        ledger_history = getattr(ledger, "history", None)
        if not callable(ledger_query) or not callable(ledger_history):
            return self._result(
                "UNKNOWN", query, "fact_lifecycle_ledger_contract_unavailable",
                checked=[], unchecked=["fact_lifecycle"], complete=False,
            )
        try:
            ledger_result = ledger_query(query.entity, query.predicate)
        except Exception as exc:
            return self._result(
                "UNKNOWN", query, "fact_ledger_query_failed:%s" % type(exc).__name__,
                checked=["fact_lifecycle"], unchecked=["evidence_store", "al_mizan"],
                complete=False,
            )
        if not isinstance(ledger_result, Mapping):
            return self._result(
                "UNKNOWN", query, "fact_ledger_returned_invalid_payload",
                checked=["fact_lifecycle"], unchecked=["evidence_store", "al_mizan"],
                complete=False,
            )
        ledger_status = ledger_result.get("status")
        if ledger_status == "conflict":
            return self._result(
                "CONFLICT", query, "fact_ledger_reports_conflict",
                checked=["fact_lifecycle.current_key"], unchecked=["evidence_store", "al_mizan"],
                complete=not bool(ledger_result.get("history_may_be_truncated", False)),
            )
        if ledger_status == "unknown":
            try:
                history = ledger_history(query.entity, query.predicate)
            except Exception as exc:
                return self._result(
                    "UNKNOWN", query, "fact_history_check_failed:%s" % type(exc).__name__,
                    checked=["fact_lifecycle.current_key"],
                    unchecked=["history_completeness"], complete=False,
                )
            dropped = int(getattr(self.memory, "fact_ledger_dropped", 0) or 0)
            if history or dropped > 0 or ledger_result.get("history_may_be_truncated", False):
                return self._result(
                    "UNKNOWN", query, "no_fact_current_at_requested_time_or_history_incomplete",
                    checked=["fact_lifecycle.current_key", "fact_lifecycle.history"],
                    unchecked=["evidence_store", "al_mizan"], complete=False,
                )
            return self._result(
                "NOT_FOUND", query, "no_fact_for_resolved_identity",
                checked=["fact_lifecycle.current_key", "fact_lifecycle.history"],
                unchecked=["other_knowledge_lanes"], complete=True,
            )
        if ledger_status != "found" or not isinstance(ledger_result.get("fact"), Mapping):
            return self._result(
                "UNKNOWN", query, "fact_ledger_returned_unrecognized_state",
                checked=["fact_lifecycle.current_key"],
                unchecked=["evidence_store", "al_mizan"], complete=False,
            )
        # Use the immutable ledger projection directly. FactLifecycle.current()
        # also refreshes its working-memory cache; ERK's read path avoids that
        # side effect and does not persist or rewrite any memory state.
        fact = dict(ledger_result["fact"])
        fact["status"] = "ACTIVE"
        fact["history"] = list(ledger_result.get("history", []))
        node_id = fact.get("evidence_node_id")
        node = getattr(self.memory, "knowledge_nodes", {}).get(node_id) if node_id else None
        if node is not None:
            node_properties = getattr(node, "properties", {})
            if not isinstance(node_properties, Mapping):
                return self._result(
                    "INSUFFICIENT_EVIDENCE", query, "evidence_node_properties_invalid",
                    checked=["fact_lifecycle.current_key", "evidence_store"],
                    unchecked=["al_mizan"], complete=False,
                )
            for field_name, expected in (
                ("entity", query.entity), ("slot", query.predicate),
                ("value", fact.get("value")),
            ):
                if str(node_properties.get(field_name)) != str(expected):
                    return self._result(
                        "INSUFFICIENT_EVIDENCE", query,
                        "fact_ledger_evidence_node_binding_mismatch",
                        checked=["fact_lifecycle.current_key", "evidence_store"],
                        unchecked=["al_mizan"], complete=False,
                    )
        evidence = []
        if node is not None:
            for item in getattr(node, "evidence", ()):
                evidence.append({
                    "source": getattr(item, "source", ""),
                    "evidence_level": getattr(item, "evidence_level", "source_reported"),
                    "confidence": getattr(item, "confidence", 0.0),
                    "observed_at": getattr(item, "observed_at", None),
                })
        evidence_sources = {item["source"] for item in evidence}
        feature = {
            "id": str(node_id or ""),
            "rank": 1,
            "score": 1.0,
            "score_margin": 1.0,
            "confidence": float(fact.get("confidence", 0.0)),
            "evidence": evidence,
            "evidence_eligible": bool(evidence_sources & {
                "user_input", "user_saved_memory",
                "host_verified_feedback", "verified_tool",
            }),
            "superseded_history": list(fact.get("history", [])),
            "superseded_conflict": False,
            "candidate": {
                "kind": "user_fact",
                "id": str(node_id or ""),
                "entity": query.entity,
                "slot": query.predicate,
                "value": fact.get("value"),
                "status": fact.get("status", "ACTIVE"),
                "properties": dict(getattr(node, "properties", {}) or {
                    "entity": query.entity, "slot": query.predicate,
                    "value": fact.get("value"), "status": fact.get("status", "ACTIVE"),
                }),
            },
            "retrieval": {
                "route": "identity_addressed_fact",
                "lexical_ranking_used": False,
                "episodic_competitors_included": False,
            },
        }
        if self.answerability_assessor is None:
            return self._result(
                "INSUFFICIENT_EVIDENCE", query, "al_mizan_assessor_not_configured",
                checked=["fact_lifecycle.current_key", "evidence_store"],
                unchecked=["al_mizan"], complete=False, candidate=feature["candidate"],
            )
        try:
            decision = self.answerability_assessor([feature])
        except Exception as exc:
            return self._result(
                "INSUFFICIENT_EVIDENCE", query,
                "al_mizan_assessment_failed:%s" % type(exc).__name__,
                checked=["fact_lifecycle.current_key", "evidence_store"],
                unchecked=["al_mizan"], complete=False, candidate=feature["candidate"],
            )
        if not isinstance(decision, Mapping) or decision.get("accept") is not True:
            reason = decision.get("reason", "al_mizan_abstained") if isinstance(decision, Mapping) else "invalid_al_mizan_decision"
            status = "CONFLICT" if "conflict" in str(reason).casefold() else "INSUFFICIENT_EVIDENCE"
            return self._result(
                status, query, str(reason),
                checked=["fact_lifecycle.current_key", "evidence_store", "al_mizan"],
                unchecked=[], complete=True, candidate=feature["candidate"],
                decision=dict(decision) if isinstance(decision, Mapping) else None,
            )
        selected_id = decision.get("id")
        if selected_id is None or str(selected_id) != str(node_id or ""):
            return self._result(
                "INSUFFICIENT_EVIDENCE", query, "al_mizan_selected_unbound_candidate",
                checked=["fact_lifecycle.current_key", "evidence_store", "al_mizan"],
                unchecked=[], complete=False, candidate=feature["candidate"],
            )
        return self._result(
            "FOUND", query, "identity_addressed_fact_accepted_by_al_mizan",
            checked=["fact_lifecycle.current_key", "evidence_store", "al_mizan"],
            unchecked=[], complete=True,
            fact={
                "entity": query.entity, "predicate": query.predicate,
                "value": fact.get("value"), "status": fact.get("status", "ACTIVE"),
                "evidence_node_id": node_id, "source": fact.get("source"),
                "evidence_level": fact.get("evidence_level"),
                "confidence": fact.get("confidence"),
                "history": list(fact.get("history", [])),
                "history_may_be_truncated": bool(
                    ledger_result.get("history_may_be_truncated", False)
                ),
            },
            decision=dict(decision),
        )

    def _retrieve_adapter_lane(self, query: KnowledgeQuery) -> Dict[str, Any]:
        retriever = self.lane_retrievers.get(query.intent)
        if retriever is None:
            return self._result(
                "UNKNOWN", query, "epistemic_lane_adapter_not_configured",
                checked=[], unchecked=[query.intent], complete=False,
            )
        try:
            payload = retriever(query)
        except Exception as exc:
            return self._result(
                "UNKNOWN", query, "lane_retrieval_failed:%s" % type(exc).__name__,
                checked=[query.intent], unchecked=[query.intent + "_evidence_review"],
                complete=False,
            )
        if not isinstance(payload, Mapping):
            return self._result(
                "UNKNOWN", query, "lane_retriever_returned_invalid_payload",
                checked=[query.intent], unchecked=[query.intent + "_validation"],
                complete=False,
            )
        status = payload.get("status", "UNKNOWN")
        if status not in RESULT_STATUSES:
            status = "UNKNOWN"
        checked = payload.get("checked", [query.intent])
        unchecked = payload.get("unchecked", [])
        complete = payload.get("complete", False)
        items = payload.get("items", [])
        metadata = payload.get("metadata", {})
        if (
            not isinstance(checked, (list, tuple))
            or not isinstance(unchecked, (list, tuple))
            or not isinstance(complete, bool)
            or not isinstance(items, (list, tuple))
            or not isinstance(metadata, Mapping)
        ):
            return self._result(
                "UNKNOWN", query, "lane_retriever_returned_invalid_certificate",
                checked=[], unchecked=[query.intent], complete=False,
            )
        return self._result(
            status, query, str(payload.get("reason", "lane_adapter_result")),
            checked=list(checked), unchecked=list(unchecked),
            complete=complete, items=list(items), lane_metadata=dict(metadata),
        )

    @staticmethod
    def _result(
        status: str,
        query: Optional[KnowledgeQuery],
        reason: str,
        *,
        checked: Sequence[str],
        unchecked: Sequence[str],
        complete: bool,
        **extra: Any,
    ) -> Dict[str, Any]:
        if status not in RESULT_STATUSES:
            raise ValueError("invalid retrieval result status")
        return {
            "status": status,
            "reason": reason,
            "query": None if query is None else {
                "intent": query.intent,
                "entity": query.entity,
                "predicate": query.predicate,
                "temporal_scope": query.temporal_scope,
                "source_text": query.source_text,
                "parser_provenance": dict(query.parser_provenance),
            },
            "completeness_certificate": {
                "complete_for_requested_scope": bool(complete),
                "checked": list(checked),
                "not_checked": list(unchecked),
                "scope": (
                    "%s:%s:%s" % (query.intent, query.entity, query.predicate)
                    if query is not None else "unresolved_query"
                ),
            },
            **extra,
        }


__all__ = [
    "KnowledgeQuery", "KnowledgeQueryCompiler", "EpistemicRetrievalKernel",
]
