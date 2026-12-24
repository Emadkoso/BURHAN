"""Contract tests for the isolated Epistemic Retrieval Kernel."""
from types import SimpleNamespace

from burhan.epistemic_retrieval import (
    EpistemicRetrievalKernel,
    KnowledgeQuery,
    KnowledgeQueryCompiler,
)


class FakeLedger:
    def __init__(self, status="found", history=None):
        self.status = "unknown" if status == "not_found" else status
        self.history_data = list(history or [])
        self.calls = []

    def query(self, entity, predicate):
        self.calls.append((entity, predicate))
        return {
            "status": self.status,
            "fact": {
                "entity": entity,
                "slot": predicate,
                "value": "BURHAN-PERSISTENCE-20261224",
                "source": "user_saved_memory",
                "evidence_level": "user_reported",
                "confidence": 0.9,
                "evidence_node_id": "fact-node-1",
            } if self.status == "found" else None,
            "history": self.history_data,
            "history_may_be_truncated": False,
        }

    def history(self, entity, predicate):
        return list(self.history_data)


class FakeFacts:
    def __init__(self, status="found", fact=None):
        self.ledger = FakeLedger(status)
        self.fact = fact or {
            "entity": "burhan",
            "slot": "persistence_test",
            "value": "BURHAN-PERSISTENCE-20261224",
            "status": "ACTIVE",
            "source": "user_saved_memory",
            "evidence_level": "user_reported",
            "confidence": 0.9,
            "evidence_node_id": "fact-node-1",
            "history": [],
        }
        self.current_calls = []

    def current(self, entity, predicate):
        self.current_calls.append((entity, predicate))
        return self.fact if self.ledger.status == "found" else None


def make_query(intent="direct_fact", **overrides):
    values = {
        "intent": intent,
        "source_text": "ما قيمة اختبار الاستمرارية الذي حفظته؟",
        "entity": "burhan" if intent == "direct_fact" else None,
        "predicate": "persistence_test" if intent == "direct_fact" else None,
    }
    values.update(overrides)
    return KnowledgeQuery(**values)


def make_memory():
    evidence = [
        SimpleNamespace(
            source="user_saved_memory",
            evidence_level="user_reported",
            confidence=0.9,
            observed_at=123.0,
        )
    ]
    node = SimpleNamespace(
        node_id="fact-node-1",
        properties={
            "entity": "burhan",
            "slot": "persistence_test",
            "value": "BURHAN-PERSISTENCE-20261224",
            "status": "ACTIVE",
        },
        evidence=evidence,
    )
    # Deliberately populate unrelated episodic material. It must never become
    # a competing candidate on the direct-fact lane.
    return SimpleNamespace(
        knowledge_nodes={"fact-node-1": node},
        episodic_memory=[{"text": "many old conversations about BURHAN"}] * 100,
        fact_ledger_dropped=0,
    )


def accepting_assessor(features):
    assert len(features) == 1
    assert features[0]["retrieval"]["episodic_competitors_included"] is False
    return {"accept": True, "id": features[0]["id"], "quote": "evidence quote"}


def test_direct_fact_uses_fact_identity_and_excludes_episodic_competitors():
    facts = FakeFacts()
    kernel = EpistemicRetrievalKernel(
        fact_lifecycle=facts,
        memory=make_memory(),
        answerability_assessor=accepting_assessor,
    )

    result = kernel.retrieve(make_query())

    assert result["status"] == "FOUND"
    assert result["fact"]["value"] == "BURHAN-PERSISTENCE-20261224"
    assert facts.ledger.calls == [("burhan", "persistence_test")]
    assert facts.current_calls == []
    assert result["completeness_certificate"]["complete_for_requested_scope"] is True
    assert result["completeness_certificate"]["not_checked"] == []


def test_fact_conflict_is_preserved_without_selecting_a_value():
    facts = FakeFacts(status="conflict")
    kernel = EpistemicRetrievalKernel(
        fact_lifecycle=facts, memory=make_memory(),
        answerability_assessor=accepting_assessor,
    )

    result = kernel.retrieve(make_query())

    assert result["status"] == "CONFLICT"
    assert "fact" not in result
    assert facts.current_calls == []


def test_missing_fact_is_not_confused_with_unknown_or_conflict():
    facts = FakeFacts(status="not_found")
    kernel = EpistemicRetrievalKernel(
        fact_lifecycle=facts, memory=make_memory(),
        answerability_assessor=accepting_assessor,
    )

    result = kernel.retrieve(make_query())

    assert result["status"] == "NOT_FOUND"
    assert result["completeness_certificate"]["complete_for_requested_scope"] is True


def test_al_mizan_abstention_is_preserved():
    facts = FakeFacts()
    kernel = EpistemicRetrievalKernel(
        fact_lifecycle=facts,
        memory=make_memory(),
        answerability_assessor=lambda features: {
            "accept": False, "reason": "evidence_not_eligible"
        },
    )

    result = kernel.retrieve(make_query())

    assert result["status"] == "INSUFFICIENT_EVIDENCE"
    assert result["reason"] == "evidence_not_eligible"


def test_missing_assessor_fails_closed():
    kernel = EpistemicRetrievalKernel(
        fact_lifecycle=FakeFacts(), memory=make_memory()
    )

    result = kernel.retrieve(make_query())

    assert result["status"] == "INSUFFICIENT_EVIDENCE"
    assert result["completeness_certificate"]["complete_for_requested_scope"] is False


def test_unresolved_semantics_abstain_instead_of_guessing():
    compiler = KnowledgeQueryCompiler()
    result = compiler.compile("ما قيمة اختبار الاستمرارية الذي حفظته؟")

    assert result["status"] == "AMBIGUOUS"
    assert result["query"] is None


def test_host_resolver_compiles_multilingual_query_to_stable_address():
    compiler = KnowledgeQueryCompiler(
        resolver=lambda text, context: {
            "intent": "direct_fact",
            "entity": "burhan",
            "predicate": "persistence_test",
            "temporal_scope": "current",
            "parser_provenance": {"resolver": "offline_test_parser"},
        }
    )
    result = compiler.compile("ما قيمة اختبار الاستمرارية الذي حفظته؟")

    assert result["status"] == "FOUND"
    assert result["query"].entity == "burhan"
    assert result["query"].predicate == "persistence_test"


def test_episodic_lane_is_separate_and_requires_its_own_adapter():
    query = make_query(
        intent="episodic", entity=None, predicate=None,
    )
    kernel = EpistemicRetrievalKernel(
        lane_retrievers={
            "episodic": lambda compiled: {
                "status": "FOUND",
                "items": [{"event_id": "event-1"}],
                "checked": ["episodic_index"],
                "unchecked": [],
                "complete": True,
            }
        }
    )

    result = kernel.retrieve(query)

    assert result["status"] == "FOUND"
    assert result["items"] == [{"event_id": "event-1"}]
    assert result["completeness_certificate"]["checked"] == ["episodic_index"]


def test_unconfigured_epistemic_lane_reports_incomplete_scope():
    query = make_query(intent="evidence", entity=None, predicate=None)
    result = EpistemicRetrievalKernel().retrieve(query)

    assert result["status"] == "UNKNOWN"
    assert result["completeness_certificate"]["complete_for_requested_scope"] is False
    assert result["completeness_certificate"]["not_checked"] == ["evidence"]


def test_historical_fact_query_is_not_misreported_as_current():
    query = make_query(temporal_scope="historical")
    kernel = EpistemicRetrievalKernel(
        fact_lifecycle=FakeFacts(), memory=make_memory(),
        answerability_assessor=accepting_assessor,
    )

    result = kernel.retrieve(query)

    assert result["status"] == "UNKNOWN"
    assert result["reason"] == "temporal_scope_requires_history_adapter"


def test_al_mizan_cannot_select_an_unbound_candidate():
    facts = FakeFacts()
    kernel = EpistemicRetrievalKernel(
        fact_lifecycle=facts,
        memory=make_memory(),
        answerability_assessor=lambda features: {
            "accept": True, "id": "some-other-fact"
        },
    )

    result = kernel.retrieve(make_query())

    assert result["status"] == "INSUFFICIENT_EVIDENCE"
    assert result["reason"] == "al_mizan_selected_unbound_candidate"


def test_expired_or_temporally_inapplicable_fact_is_unknown_not_not_found():
    facts = FakeFacts(status="found")
    facts.ledger.status = "unknown"
    facts.ledger.history_data = [{"event_id": "old-fact-event"}]
    kernel = EpistemicRetrievalKernel(
        fact_lifecycle=facts, memory=make_memory(),
        answerability_assessor=accepting_assessor,
    )

    result = kernel.retrieve(make_query())

    assert result["status"] == "UNKNOWN"
    assert result["reason"] == "no_fact_current_at_requested_time_or_history_incomplete"


def test_fact_value_must_match_its_bound_evidence_node():
    facts = FakeFacts()
    memory = make_memory()
    memory.knowledge_nodes["fact-node-1"].properties["value"] = "different-value"
    kernel = EpistemicRetrievalKernel(
        fact_lifecycle=facts, memory=memory,
        answerability_assessor=accepting_assessor,
    )

    result = kernel.retrieve(make_query())

    assert result["status"] == "INSUFFICIENT_EVIDENCE"
    assert result["reason"] == "fact_ledger_evidence_node_binding_mismatch"


def test_al_mizan_acceptance_must_identify_the_exact_evidence_node():
    kernel = EpistemicRetrievalKernel(
        fact_lifecycle=FakeFacts(),
        memory=make_memory(),
        answerability_assessor=lambda features: {"accept": True},
    )

    result = kernel.retrieve(make_query())

    assert result["status"] == "INSUFFICIENT_EVIDENCE"
    assert result["reason"] == "al_mizan_selected_unbound_candidate"
