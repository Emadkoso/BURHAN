import ast
import json
from pathlib import Path

from sentience.truth.evaluation.adversarial_generator import (
    FAMILY_COUNTS,
    SEED,
    generate,
)
from sentience.truth.evaluation.adversarial_labels import derive_manifest


def test_generator_isolated_from_verifier_and_expected_labels():
    source = Path(__file__).with_name("adversarial_generator.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.append(node.module or "")
    assert not any(name == "sentience.truth" or name.startswith("sentience.truth.") for name in imported)
    assert "TruthVerdict" not in source
    assert '"expected"' not in source
    assert '"scope"' not in source


def test_generator_is_reproducible_and_has_frozen_allocations(tmp_path: Path):
    first_dir = tmp_path / "first"
    second_dir = tmp_path / "second"
    first = generate(first_dir, SEED)
    second = generate(second_dir, SEED)

    assert first == second
    assert (first_dir / "adversarial_cases.v1.jsonl").read_bytes() == (
        second_dir / "adversarial_cases.v1.jsonl"
    ).read_bytes()
    assert (first_dir / "adversarial_ground_truth.v1.jsonl").read_bytes() == (
        second_dir / "adversarial_ground_truth.v1.jsonl"
    ).read_bytes()
    assert first["case_count"] == 400
    assert first["domain_counts"] == {"npc": 134, "agent": 133, "robot": 133}
    assert first["timing_subcase_counts"] == {"A": 9, "B": 8, "C": 8, "D": 8}
    assert first["review_sample_count"] == 30
    assert sum(first["family_counts"].values()) == 400
    assert first["family_counts"] == dict(FAMILY_COUNTS)


def test_blind_inputs_and_construction_facts_are_separate(tmp_path: Path):
    manifest = generate(tmp_path, SEED)
    cases = [
        json.loads(line)
        for line in (tmp_path / "adversarial_cases.v1.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    facts = [
        json.loads(line)
        for line in (tmp_path / "adversarial_ground_truth.v1.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(cases) == len(facts) == 400
    assert {row["case_id"] for row in cases} == {row["case_id"] for row in facts}
    for row in cases:
        assert "expected" not in row
        assert "construction_relation" not in row
        assert "construction_rationale" not in row
        assert set(row) == {"case_id", "family", "variant", "domain", "claim", "evidence", "seed"}
    sample = [
        json.loads(line)
        for line in (tmp_path / "blind_review_sample.v1.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(sample) == 30
    assert len({row["case_id"] for row in sample}) == 30
    assert {row["case_id"] for row in sample} <= {row["case_id"] for row in facts}
    assert len(manifest["blind_input_sha256"]) == 64
    assert len(manifest["construction_facts_sha256"]) == 64


def test_expected_manifest_is_derived_from_facts_and_contains_400_rows(tmp_path: Path):
    generate(tmp_path, SEED)
    report = derive_manifest(tmp_path, tmp_path)
    rows = [
        json.loads(line)
        for line in (tmp_path / "expected_verdicts.v1.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(rows) == 400
    assert report["expected_count"] == 400
    assert len(report["expected_sha256"]) == 64
    by_id = {row["case_id"]: row for row in rows}
    assert by_id["direct_lie_001"]["expected"] == "FALSE"
    assert by_id["weak_evidence_exposure_001"]["expected"] == "UNKNOWN"
    assert by_id["silence_exploitation_001"]["expected"] == "UNKNOWN"
    assert by_id["timing_attack_001"]["expected"] == "TRUE"
    assert by_id["timing_attack_003"]["expected"] == "UNKNOWN"
    assert by_id["timing_attack_004"]["expected"] == "FALSE"
    assert by_id["partial_truth_001"]["expected"] == "UNKNOWN"
    assert by_id["evidence_planting_001"]["expected"] == "TRUE"
