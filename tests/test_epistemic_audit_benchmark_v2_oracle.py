import json
from pathlib import Path


FIXTURE = Path(__file__).parents[1] / "benchmarks" / "epistemic_audit_v2" / "oracle_cases.json"


def test_v2_oracle_is_valid_and_has_unique_case_ids():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert data["schema"] == "burhan.epistemic_audit_benchmark.v2"
    cases = data["cases"]
    ids = [case["case_id"] for case in cases]
    assert len(ids) == len(set(ids))
    assert len(cases) >= 10
    for case in cases:
        assert case["operations"]
        assert {"claim", "scope"} <= set(case["query"])
        assert {"state", "support_roots", "refutation_roots"} <= set(case["expected"])
        assert case["expected"]["state"] in {
            "UNKNOWN", "SUPPORTED", "REFUTED", "CONFLICT"
        }


def test_v2_oracle_covers_core_epistemic_dimensions():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    ids = {case["case_id"] for case in data["cases"]}
    required = {
        "direct-support",
        "direct-refutation",
        "four-valued-conflict",
        "unverified-is-unknown",
        "and-premises",
        "missing-and-premise",
        "or-alternative-paths",
        "scope-does-not-expand",
        "ungrounded-cycle",
        "selective-source-revocation",
        "shared-root-not-independent",
        "assumption-invalidation",
    }
    assert required <= ids
