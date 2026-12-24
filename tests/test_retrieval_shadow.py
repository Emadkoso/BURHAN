from burhan.retrieval_shadow import RetrievalShadowComparator, summarize_shadow_reports


def test_shadow_agreement_does_not_change_production_or_write_memory():
    comparator = RetrievalShadowComparator(
        legacy_retriever=lambda query, context: {
            "status": "FOUND", "fact": {"evidence_node_id": "node-1", "value": "secret"}
        },
        erk_retriever=lambda query, context: {
            "status": "FOUND", "fact": {"evidence_node_id": "node-1", "value": "secret"}
        },
    )
    result = comparator.compare("saved fact?")
    assert result["classification"] == "AGREEMENT"
    assert result["production_result"] == "UNCHANGED"
    assert result["memory_written"] is False
    assert "secret" not in repr(result)


def test_shadow_detects_legacy_only_without_promoting_either_result():
    comparator = RetrievalShadowComparator(
        legacy_retriever=lambda query, context: {"status": "FOUND", "fact": {"id": "old"}},
        erk_retriever=lambda query, context: {"status": "UNKNOWN"},
    )
    result = comparator.compare("query")
    assert result["classification"] == "LEGACY_ONLY"
    assert result["production_result"] == "UNCHANGED"


def test_shadow_detects_erk_only_and_identity_disagreement():
    erk_only = RetrievalShadowComparator(
        legacy_retriever=lambda q, c: {"status": "NOT_FOUND"},
        erk_retriever=lambda q, c: {"status": "FOUND", "fact": {"id": "new"}},
    ).compare("query")
    assert erk_only["classification"] == "ERK_ONLY"
    different = RetrievalShadowComparator(
        legacy_retriever=lambda q, c: {"status": "FOUND", "fact": {"id": "a"}},
        erk_retriever=lambda q, c: {"status": "FOUND", "fact": {"id": "b"}},
    ).compare("query")
    assert different["classification"] == "DISAGREEMENT"


def test_shadow_isolates_callback_context_and_captures_errors():
    seen = []
    def legacy(q, context):
        context["changed"] = True
        return {"status": "FOUND"}
    def erk(q, context):
        seen.append("changed" in context)
        raise RuntimeError("do not expose details")
    result = RetrievalShadowComparator(
        legacy_retriever=legacy, erk_retriever=erk
    ).compare("query", {"original": True})
    assert seen == [False]
    assert result["classification"] == "ERROR"
    assert result["erk"]["reason"] == "retriever_exception"


def test_summary_aggregates_without_retaining_query_or_values():
    reports = [
        {"classification": "AGREEMENT", "query": "private", "fact": "secret"},
        {"classification": "LEGACY_ONLY"},
        {"classification": "AGREEMENT"},
    ]
    summary = summarize_shadow_reports(reports)
    assert summary["total"] == 3
    assert summary["classifications"] == {"AGREEMENT": 2, "LEGACY_ONLY": 1}
    assert summary["agreement_rate"] == 2 / 3
    assert "private" not in repr(summary)
