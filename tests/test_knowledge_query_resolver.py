"""Tests for the deterministic offline multilingual query resolver."""
from burhan.epistemic_retrieval import KnowledgeQueryCompiler
from burhan.knowledge_query_resolver import (
    DeterministicKnowledgeQueryResolver,
    normalize_query_text,
)


def make_resolver():
    return DeterministicKnowledgeQueryResolver(
        entity_aliases={
            "burhan": ("burhan", "برهان"),
        },
        predicate_aliases={
            "persistence_test": (
                "persistence_test",
                "اختبار الاستمرارية",
                "قيمة الاستمرارية",
            ),
        },
    )


def test_arabic_mixed_query_resolves_to_exact_fact_identity():
    compiler = KnowledgeQueryCompiler(resolver=make_resolver())
    result = compiler.compile("ما قيمة persistence_test التي حفظتها لـ burhan؟")

    assert result["status"] == "FOUND"
    assert result["query"].entity == "burhan"
    assert result["query"].predicate == "persistence_test"
    assert result["query"].temporal_scope == "current"
    assert result["query"].parser_provenance["semantic_model_used"] is False


def test_english_query_resolves_to_same_identity():
    compiler = KnowledgeQueryCompiler(resolver=make_resolver())
    result = compiler.compile("What is the saved persistence_test value for BURHAN?")

    assert result["status"] == "FOUND"
    assert (result["query"].entity, result["query"].predicate) == (
        "burhan", "persistence_test"
    )


def test_arabic_diacritics_and_alef_variants_normalize_deterministically():
    assert normalize_query_text("إِخْتِبَارُ الاستمراريّة") == "اختبار الاستمرارية"
    compiler = KnowledgeQueryCompiler(resolver=make_resolver())
    result = compiler.compile("ما قيمة اختبار الاستمرارية المحفوظة لِبُرْهَان؟")
    assert result["status"] == "FOUND"
    assert result["query"].entity == "burhan"


def test_missing_entity_or_predicate_abstains():
    compiler = KnowledgeQueryCompiler(resolver=make_resolver())
    result = compiler.compile("ما قيمة persistence_test؟")
    assert result["status"] == "AMBIGUOUS"
    assert result["query"] is None


def test_multiple_entity_matches_abstain_instead_of_choosing():
    resolver = DeterministicKnowledgeQueryResolver(
        entity_aliases={"burhan": ("burhan",), "project_x": ("project x",)},
        predicate_aliases={"persistence_test": ("persistence_test",)},
    )
    result = KnowledgeQueryCompiler(resolver=resolver).compile(
        "Compare burhan and project x persistence_test"
    )
    assert result["status"] == "AMBIGUOUS"
    assert result["query"] is None


def test_token_boundaries_prevent_substring_identity_collision():
    resolver = DeterministicKnowledgeQueryResolver(
        entity_aliases={"art": ("art",)},
        predicate_aliases={"persistence_test": ("persistence_test",)},
    )
    result = KnowledgeQueryCompiler(resolver=resolver).compile(
        "What is persistence_test for cartography?"
    )
    assert result["status"] == "AMBIGUOUS"


def test_historical_scope_is_explicit_and_not_rewritten_as_current():
    result = KnowledgeQueryCompiler(resolver=make_resolver()).compile(
        "What was the historical persistence_test for burhan?"
    )
    assert result["status"] == "FOUND"
    assert result["query"].temporal_scope == "historical"


def test_stress_many_unrelated_terms_do_not_change_identity_resolution():
    resolver = make_resolver()
    noise = " ".join("archive_note_%03d" % index for index in range(500))
    compiler = KnowledgeQueryCompiler(resolver=resolver)
    result = compiler.compile(
        "ما قيمة persistence_test التي حفظتها لـ burhan؟ " + noise
    )
    assert result["status"] == "FOUND"
    assert (result["query"].entity, result["query"].predicate) == (
        "burhan", "persistence_test"
    )
    assert result["query"].parser_provenance["memory_search_used"] is False
