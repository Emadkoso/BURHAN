"""Regression tests for strict dimension-specific benchmark answer scoring."""
from benchmarks.universal_cognitive_benchmark_v4 import Execution, Task, score_execution


def _task(dimension="persistent_memory", expected="2ATTCU67KS-00"):
    return Task(
        task_id=f"{dimension}-test",
        family_id=f"{dimension}-family",
        dimension=dimension,
        setup=("Remember this synthetic reference: 2ATTCU67KS-00.",),
        prompt="What synthetic reference did I ask you to remember?",
        expected_answer=expected,
    )


def _score(answer, dimension="persistent_memory", expected="2ATTCU67KS-00"):
    return score_execution(_task(dimension, expected), Execution(answer=answer))


def test_persistent_memory_accepts_plain_reference():
    result = _score("2ATTCU67KS-00")
    assert result["answer_match"] is True
    assert result["answer_match_method"] == "standalone_synthetic_reference"


def test_persistent_memory_accepts_natural_language_with_reference():
    result = _score("After restart, the reference was 2ATTCU67KS-00.")
    assert result["answer_match"] is True


def test_persistent_memory_accepts_json_and_markdown_wrappers():
    answer = ' ```json\n{"response": "2ATTCU67KS-00", "tool_call": null}\n``` '
    result = _score(answer)
    assert result["answer_match"] is True


def test_persistent_memory_rejects_wrong_reference():
    result = _score("The reference was 2ATTCU67KS-01.")
    assert result["answer_match"] is False


def test_persistent_memory_rejects_expected_plus_conflicting_reference():
    result = _score("2ATTCU67KS-00 is correct, but perhaps 9ZZZZZZZZZ-12.")
    assert result["answer_match"] is False


def test_persistent_memory_rejects_partial_reference():
    result = _score("2ATTCU67KS")
    assert result["answer_match"] is False


def test_persistent_memory_rejects_reference_embedded_in_longer_identifier():
    result = _score("X2ATTCU67KS-00Y")
    assert result["answer_match"] is False


def test_persistent_memory_rejects_answer_without_reference():
    result = _score("I remember that you asked me to save a reference.")
    assert result["answer_match"] is False


def test_non_memory_dimensions_keep_normalized_exact_matching():
    result = _score(
        " The answer is 2ATTCU67KS-00. ",
        dimension="cross_lingual_semantic_retrieval",
    )
    assert result["answer_match"] is False
    assert result["answer_match_method"] == "normalized_exact"


def test_non_memory_dimensions_still_accept_exact_answer_with_whitespace_normalization():
    result = _score(
        "  2ATTCU67KS-00  ",
        dimension="cross_lingual_semantic_retrieval",
    )
    assert result["answer_match"] is True
