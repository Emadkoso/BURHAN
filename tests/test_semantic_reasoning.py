import pytest

from burhan.semantic_understanding import SemanticFrame
from burhan.semantic_reasoning import InferenceRule, RuleAtom, SemanticReasoner


def frame(frame_id, facts, *, confidence=0.95, temporal_status="current"):
    entities = []
    relations = []
    labels = {}
    for i, (subject, predicate, obj, polarity, rel_confidence) in enumerate(facts):
        for label in (subject, obj):
            if label not in labels:
                entity_id = "e%d" % len(labels)
                labels[label] = entity_id
                entities.append({"entity_id": entity_id, "label": label})
        relations.append({
            "relation_id": "r%d" % i,
            "subject_id": labels[subject],
            "predicate": predicate,
            "object_id": labels[obj],
            "polarity": polarity,
            "confidence": rel_confidence,
            "evidence": ["statement-%d" % i],
        })
    return SemanticFrame.from_dict({
        "text": "evidence " + frame_id,
        "language_tag": "en",
        "scripts": ["Latn"],
        "entities": entities,
        "relations": relations,
        "confidence": confidence,
        "temporal_status": temporal_status,
        "provenance": {"frame_id": frame_id},
    })


def rule(rule_id, premises, conclusion, confidence=0.9):
    return {
        "rule_id": rule_id,
        "premises": premises,
        "conclusion": conclusion,
        "confidence": confidence,
    }


def atom(subject, predicate, obj, polarity="positive"):
    return {
        "subject": subject, "predicate": predicate,
        "object": obj, "polarity": polarity,
    }


def test_transitive_inference_tracks_both_sources_and_rule():
    rules = [rule("transitive-owns", [
        atom("$x", "owns", "$y"),
        atom("$y", "owns", "$z"),
    ], atom("$x", "owns", "$z"))]
    result = SemanticReasoner(rules).reason([
        frame("f1", [("Alice", "owns", "Book", "positive", 0.9)]),
        frame("f2", [("Book", "owns", "Cover", "positive", 0.8)]),
    ])
    inferred = [x for x in result["facts"] if x["inferred"]]
    assert len(inferred) == 1
    assert (inferred[0]["subject"], inferred[0]["object"]) == ("Alice", "Cover")
    assert inferred[0]["confidence"] == pytest.approx(0.8)
    assert set(inferred[0]["source_ids"]) == {"f1", "f2"}
    assert {x["rule_id"] for x in inferred[0]["derivation"]} == {"transitive-owns"}
    assert result["status"] == "reasoned"


def test_direct_polarity_conflict_blocks_inference_and_reports_abstention():
    rules = [rule("owns-chain", [
        atom("$x", "owns", "$y"),
        atom("$y", "owns", "$z"),
    ], atom("$x", "owns", "$z"))]
    result = SemanticReasoner(rules).reason([
        frame("positive", [("Alice", "owns", "Book", "positive", 0.9)]),
        frame("negative", [("Alice", "owns", "Book", "negative", 0.9)]),
        frame("other", [("Book", "owns", "Cover", "positive", 0.9)]),
    ])
    assert result["inferred_fact_count"] == 0
    assert len(result["conflicts"]) == 1
    assert result["conflicts"][0]["status"] == "unresolved_conflict"
    assert result["abstentions"][0]["reason"] == "conflicting_polarities"


def test_negative_premise_is_not_silently_treated_as_positive():
    rules = [rule("positive-only", [
        atom("$x", "owns", "$y", "positive"),
    ], atom("$x", "may-own", "$y"))]
    result = SemanticReasoner(rules).reason([
        frame("f1", [("Alice", "owns", "Book", "negative", 0.9)])
    ])
    assert result["inferred_fact_count"] == 0
    assert result["status"] == "no_inference"


def test_abstained_and_unasserted_frames_are_not_premises():
    rules = [rule("derive", [
        atom("$x", "owns", "$y"),
    ], atom("$x", "has", "$y"))]
    abstained = SemanticFrame.from_dict({
        "text": "unknown", "status": "abstained", "confidence": 0.0
    })
    unasserted = frame("f1", [("Alice", "owns", "Book", "positive", 0.9)])
    unasserted = SemanticFrame.from_dict({
        **unasserted.to_dict(),
        "relations": [{
            **unasserted.to_dict()["relations"][0], "modality": "possible"
        }],
    })
    result = SemanticReasoner(rules).reason([abstained, unasserted])
    assert result["input_fact_count"] == 0
    assert result["inferred_fact_count"] == 0


def test_rule_variables_must_be_bound_by_premises():
    with pytest.raises(ValueError, match="unbound"):
        InferenceRule.from_dict(rule(
            "bad", [atom("$x", "owns", "$y")],
            atom("$x", "knows", "$z"),
        ))


def test_rule_schema_rejects_empty_premises_and_invalid_confidence():
    with pytest.raises(ValueError, match="at least one"):
        InferenceRule.from_dict({
            "rule_id": "empty", "premises": [],
            "conclusion": atom("$x", "knows", "$y"),
        })
    with pytest.raises(ValueError):
        InferenceRule.from_dict(rule(
            "bad-confidence", [atom("$x", "owns", "$y")],
            atom("$x", "has", "$y"), 1.5,
        ))


def test_multi_hop_reasoning_is_bounded_and_terminates():
    rules = [rule("copy", [
        atom("$x", "linked", "$y")
    ], atom("$x", "linked", "$y"))]
    result = SemanticReasoner(rules, max_depth=2).reason([
        frame("f1", [("A", "linked", "B", "positive", 0.8)])
    ])
    assert result["inferred_fact_count"] == 0
    assert result["status"] == "no_inference"


def test_reasoner_rejects_invalid_limits_and_non_frames():
    with pytest.raises(ValueError):
        SemanticReasoner(max_depth=0)
    with pytest.raises(TypeError):
        SemanticReasoner().reason(["not a frame"])


def test_fact_temporal_scope_is_not_mixed_between_frames():
    rules = [rule("chain", [
        atom("$x", "owns", "$y"),
        atom("$y", "owns", "$z"),
    ], atom("$x", "owns", "$z"))]
    result = SemanticReasoner(rules).reason([
        frame("past", [("Alice", "owns", "Book", "positive", 0.9)], temporal_status="past"),
        frame("now", [("Book", "owns", "Cover", "positive", 0.9)], temporal_status="current"),
    ])
    assert result["inferred_fact_count"] == 0



def test_conflict_created_by_inference_is_reported_and_withheld():
    rules = [rule("derive-negative", [
        atom("$x", "owns", "$y", "positive"),
    ], atom("$x", "owns", "$y", "negative"))]
    result = SemanticReasoner(rules).reason([
        frame("assertion", [("Alice", "owns", "Book", "positive", 0.9)])
    ])
    assert result["inferred_fact_count"] == 1
    assert len(result["conflicts"]) == 1
    assert result["facts"] == []
    assert result["conflicts"][0]["status"] == "unresolved_conflict"



def test_agent_can_include_auditable_reasoning_without_granting_authority():
    import json
    from burhan import UniversalAgentBrain
    from burhan.semantic_understanding import UniversalSemanticUnderstanding

    captured = {}
    parser = lambda text, **kwargs: {
        "entities": [
            {"entity_id": "a", "label": "Alice"},
            {"entity_id": "b", "label": "Book"},
        ],
        "relations": [{
            "relation_id": "r1", "subject_id": "a", "predicate": "owns",
            "object_id": "b", "polarity": "positive", "modality": "asserted",
            "confidence": 0.9, "evidence": ["explicit user statement"],
        }],
        "confidence": 0.9,
    }
    reasoner = SemanticReasoner([rule(
        "ownership-to-possession",
        [atom("$x", "owns", "$y")],
        atom("$x", "possesses", "$y"),
    )])

    def model(messages):
        captured.update(json.loads(messages[-1]["content"]))
        return '{"response":"recorded","tool_call":null}'

    brain = UniversalAgentBrain(
        model,
        semantic_understanding=UniversalSemanticUnderstanding(parser),
        semantic_reasoner=reasoner,
    )
    result = brain.run("Alice owns a book.")
    assert result["semantic_reasoning"]["inferred_fact_count"] == 1
    assert captured["semantic_reasoning_untrusted_data"]["inferred_fact_count"] == 1
    assert "not authorization" in brain.system_prompt
    assert result["semantic_reasoning_error"] is None



def test_direct_inference_rule_objects_cannot_bypass_validation():
    malformed = InferenceRule(
        "bad-direct",
        (RuleAtom("$x", "owns", "$y"),),
        RuleAtom("$x", "knows", "$z"),
        0.9,
    )
    with pytest.raises(ValueError, match="unbound"):
        SemanticReasoner([malformed])


def test_multiple_derivations_preserve_all_proof_sources():
    rules = [
        rule("owns-to-knows", [atom("$x", "owns", "$y")], atom("$x", "knows", "$y")),
        rule("likes-to-knows", [atom("$x", "likes", "$y")], atom("$x", "knows", "$y")),
    ]
    result = SemanticReasoner(rules).reason([
        frame("owns-source", [("Alice", "owns", "Book", "positive", 0.8)]),
        frame("likes-source", [("Alice", "likes", "Book", "positive", 0.7)]),
    ])
    inferred = [
        fact for fact in result["facts"]
        if fact["inferred"] and fact["predicate"] == "knows"
    ]
    assert len(inferred) == 1
    assert set(inferred[0]["source_ids"]) == {"owns-source", "likes-source"}
    assert {proof["rule_id"] for proof in inferred[0]["derivation"]} == {
        "owns-to-knows", "likes-to-knows"
    }



def test_reasoner_never_exceeds_max_facts_when_input_fills_budget():
    reasoner = SemanticReasoner([
        rule("derive", [atom("$x", "owns", "$y")], atom("$x", "possesses", "$y"))
    ], max_facts=1)
    result = reasoner.reason([
        frame("only-input", [("Alice", "owns", "Book", "positive", 0.9)])
    ])

    assert result["fact_count"] == 1
    assert result["inferred_fact_count"] == 0
    assert result["status"] == "bounded"
