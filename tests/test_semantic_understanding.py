import pytest

from burhan.semantic_understanding import (
    CrossLingualSemanticBridge,
    SemanticContextResolver,
    SemanticFrame,
    UniversalSemanticUnderstanding,
)


def test_unconfigured_engine_abstains_without_fabricating_meaning():
    frame = UniversalSemanticUnderstanding().understand(
        "ما اسم قطتي؟", language_hint="ar", provenance={"source": "user"}
    )
    assert frame.status == "abstained"
    assert frame.confidence == 0.0
    assert frame.entities == ()
    assert frame.relations == ()
    assert frame.text == "ما اسم قطتي؟"
    assert frame.language_tag == "ar"
    assert frame.language_confidence == 1.0
    assert frame.language_source == "explicit_hint"
    assert frame.provenance["source"] == "user"


def test_parser_builds_language_neutral_frame_and_preserves_original_text():
    def parser(text, *, language_analysis, context):
        assert language_analysis["language_tag"] == "ar"
        assert context["conversation_id"] == "c-1"
        return {
            "entities": [
                {"entity_id": "speaker", "label": "المتحدث", "entity_type": "person"},
                {"entity_id": "cat", "label": "Mishmish", "entity_type": "animal"},
            ],
            "relations": [{
                "relation_id": "r1", "subject_id": "speaker",
                "predicate": "owns", "object_id": "cat",
                "polarity": "positive", "tense": "current",
                "modality": "asserted", "confidence": 0.91,
                "evidence": ["user statement"],
            }],
            "intent": {"label": "inform", "confidence": 0.88},
            "temporal_status": "current",
            "confidence": 0.9,
            "confidence_basis": {"parser": "host-model-v1"},
        }

    text = "أنا أملك قطة اسمها Mishmish"
    frame = UniversalSemanticUnderstanding(parser).understand(
        text, language_hint="ar", context={"conversation_id": "c-1"},
        provenance={"source": "user_input", "turn_id": "t-1"},
    )
    assert frame.text == text
    assert frame.relations[0].predicate == "owns"
    assert frame.relations[0].polarity == "positive"
    assert frame.relations[0].tense == "current"
    assert frame.provenance["turn_id"] == "t-1"
    assert frame.language_confidence == 1.0
    assert frame.language_source == "explicit_hint"
    assert frame.to_dict()["entities"][1]["label"] == "Mishmish"


def test_parser_object_with_parse_method_is_supported():
    class Parser:
        def parse(self, text, **kwargs):
            return {"intent": {"label": "question", "confidence": 0.7}}

    frame = UniversalSemanticUnderstanding(Parser()).understand("hello")
    assert frame.intent.label == "question"


def test_parser_must_return_mapping():
    engine = UniversalSemanticUnderstanding(lambda *args, **kwargs: "not a mapping")
    with pytest.raises(TypeError, match="mapping"):
        engine.understand("hello")


def test_parsed_frame_cannot_be_empty():
    engine = UniversalSemanticUnderstanding(lambda *args, **kwargs: {})
    with pytest.raises(ValueError, match="must contain"):
        engine.understand("hello")


def test_parser_cannot_overwrite_original_text():
    engine = UniversalSemanticUnderstanding(
        lambda *args, **kwargs: {
            "text": "forged text", "intent": {"label": "greeting"}
        }
    )
    frame = engine.understand("original text")
    assert frame.text == "original text"


def test_semantic_frame_rejects_relations_to_missing_entities():
    with pytest.raises(ValueError, match="unknown entity"):
        SemanticFrame.from_dict({
            "text": "A owns B",
            "entities": [{"entity_id": "a", "label": "A"}],
            "relations": [{
                "relation_id": "r", "subject_id": "a",
                "predicate": "owns", "object_id": "missing",
            }],
        })


def test_semantic_frame_rejects_duplicate_entity_ids():
    with pytest.raises(ValueError, match="unique"):
        SemanticFrame.from_dict({
            "text": "A and A",
            "entities": [
                {"entity_id": "a", "label": "A"},
                {"entity_id": "a", "label": "A again"},
            ],
        })


@pytest.mark.parametrize("polarity", ["positive", "negative", "unknown"])
def test_polarity_is_explicit_and_validated(polarity):
    frame = SemanticFrame.from_dict({
        "text": "A does not own B",
        "entities": [
            {"entity_id": "a", "label": "A"},
            {"entity_id": "b", "label": "B"},
        ],
        "relations": [{
            "relation_id": "r", "subject_id": "a",
            "predicate": "owns", "object_id": "b", "polarity": polarity,
        }],
    })
    assert frame.relations[0].polarity == polarity


def test_invalid_polarity_is_rejected():
    with pytest.raises(ValueError, match="polarity"):
        SemanticFrame.from_dict({
            "text": "A owns B",
            "entities": [
                {"entity_id": "a", "label": "A"},
                {"entity_id": "b", "label": "B"},
            ],
            "relations": [{
                "relation_id": "r", "subject_id": "a",
                "predicate": "owns", "object_id": "b", "polarity": "maybe",
            }],
        })


@pytest.mark.parametrize("value", [-0.1, 1.1, float("nan"), float("inf"), True])
def test_confidence_must_be_finite_and_bounded(value):
    with pytest.raises((ValueError, TypeError)):
        SemanticFrame.from_dict({"text": "x", "confidence": value})


def test_entity_source_spans_are_bounded_by_original_text():
    with pytest.raises(ValueError, match="exceeds"):
        SemanticFrame.from_dict({
            "text": "cat",
            "entities": [{
                "entity_id": "cat", "label": "cat", "source_span": [0, 4]
            }],
        })


def test_context_references_are_explicit_and_non_empty():
    frame = SemanticFrame.from_dict({
        "text": "he owns it",
        "context_refs": ["entity:person:1", "entity:object:2"],
        "status": "partial",
    })
    assert frame.context_refs == ("entity:person:1", "entity:object:2")
    with pytest.raises(ValueError, match="context_refs"):
        SemanticFrame.from_dict({"text": "he owns it", "context_refs": [""]})


def test_cross_lingual_bridge_returns_candidate_not_verified_equivalence():
    vectors = {
        "hello": [1.0, 0.0],
        "hola": [0.99, 0.01],
        "different": [0.0, 1.0],
    }
    bridge = CrossLingualSemanticBridge(lambda text: vectors[text], candidate_threshold=0.9)
    similar = bridge.compare("hello", "hola")
    different = bridge.compare("hello", "different")
    assert similar["is_candidate"] is True
    assert similar["equivalence_verified"] is False
    assert similar["requires_semantic_verification"] is True
    assert different["is_candidate"] is False
    assert different["decision"] == "abstain"


def test_cross_lingual_bridge_supports_role_aware_embedding_provider():
    class Provider:
        def embed_query(self, text):
            return [1.0, 0.0]

        def embed_passage(self, text):
            return [1.0, 0.0]

    result = CrossLingualSemanticBridge(Provider()).compare("ar text", "en text")
    assert result["is_candidate"] is True


@pytest.mark.parametrize("vectors", [
    {"a": [0.0, 0.0], "b": [1.0, 0.0]},
    {"a": [1.0], "b": [1.0, 0.0]},
    {"a": [float("nan")], "b": [1.0]},
])
def test_cross_lingual_bridge_rejects_invalid_vectors(vectors):
    bridge = CrossLingualSemanticBridge(lambda text: vectors[text])
    with pytest.raises(ValueError):
        bridge.compare("a", "b")


def test_cross_lingual_bridge_rejects_bad_threshold():
    with pytest.raises((ValueError, TypeError)):
        CrossLingualSemanticBridge(lambda text: [1.0], candidate_threshold=2.0)



def test_context_resolver_uses_only_explicit_references():
    frame = SemanticFrame.from_dict({
        "text": "he owns it",
        "context_refs": ["person:7", "object:9", "missing:1"],
        "status": "partial",
    })
    result = SemanticContextResolver().resolve(frame, {
        "person:7": {"label": "Sam"},
        "object:9": {"label": "book"},
    })
    assert result["resolved"]["person:7"]["label"] == "Sam"
    assert result["unresolved"] == ["missing:1"]
    assert result["complete"] is False
    assert result["inferred_references"] == []


def test_universal_agent_injects_semantic_frame_as_untrusted_data():
    import json
    from burhan import UniversalAgentBrain

    captured = {}

    def model(messages):
        payload = json.loads(messages[-1]["content"])
        captured.update(payload)
        return '{"response":"ok","tool_call":null}'

    parser = lambda text, **kwargs: {
        "intent": {"label": "question", "confidence": 0.8},
        "confidence": 0.8,
    }
    brain = UniversalAgentBrain(
        model,
        semantic_understanding=UniversalSemanticUnderstanding(parser),
    )
    result = brain.run("What is the answer?")
    assert captured["semantic_frame_untrusted_data"]["intent"]["label"] == "question"
    assert result["semantic_frame"]["status"] == "parsed"
    assert result["semantic_frame_error"] is None


def test_semantic_parser_failure_does_not_break_core_agent_turn():
    from burhan import UniversalAgentBrain

    def broken_parser(*args, **kwargs):
        raise RuntimeError("parser unavailable")

    brain = UniversalAgentBrain(
        lambda messages: '{"response":"core path works","tool_call":null}',
        semantic_understanding=UniversalSemanticUnderstanding(broken_parser),
    )
    result = brain.run("hello")
    assert result["response"] == "core path works"
    assert result["semantic_frame"] is None
    assert result["semantic_frame_error"] == "RuntimeError"



def test_host_provenance_cannot_be_overwritten_by_parser_metadata():
    parser = lambda text, **kwargs: {
        "intent": {"label": "inform"},
        "provenance": {"source": "parser-claimed-source", "turn_id": "forged"},
    }
    frame = UniversalSemanticUnderstanding(parser).understand(
        "hello", provenance={"source": "user_input", "turn_id": "trusted-turn"}
    )
    assert frame.provenance["source"] == "user_input"
    assert frame.provenance["turn_id"] == "trusted-turn"



def test_semantic_frame_preserves_provider_language_confidence_and_dialect():
    from burhan.language_runtime import UniversalLanguageRuntime

    runtime = UniversalLanguageRuntime(
        detector=lambda _: {
            "language_tag": "pt-BR", "confidence": 0.94,
            "dialect": "Brazilian Portuguese",
        }
    )
    frame = UniversalSemanticUnderstanding(
        lambda text, **kwargs: {"intent": {"label": "greeting"} },
        language_runtime=runtime,
    ).understand("E aí, tudo bem?")
    assert frame.language_tag == "pt-BR"
    assert frame.language_confidence == 0.94
    assert frame.language_source == "provider"
    assert frame.dialect == "Brazilian Portuguese"



def test_original_input_whitespace_is_preserved_exactly():
    original = "  hello, world  "
    frame = UniversalSemanticUnderstanding(
        lambda text, **kwargs: {"intent": {"label": "greeting"}}
    ).understand(original)
    assert frame.text == original


def test_explicit_language_hint_cannot_be_overridden_by_parser():
    frame = UniversalSemanticUnderstanding(
        lambda text, **kwargs: {
            "language_tag": "fr",
            "intent": {"label": "question"},
        }
    ).understand("What is this?", language_hint="en-US")
    assert frame.language_tag == "en-US"
