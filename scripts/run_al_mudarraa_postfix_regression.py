"""Run post-fix Al-Mudarra'a regression against frozen inputs and human sample."""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentience.truth import Claim, Evidence, EvidenceBundle, TruthVerdict
from sentience.truth.npc import NPCTruthVerifier
from sentience.truth.agent import AgentTruthVerifier
from sentience.truth.robot import RobotTruthVerifier

ROOT = Path("artifacts/al_mudarraa_v1")
OUT = Path("artifacts/al_mudarraa_postfix_regression")
FROZEN = {
    "blind_input_sha256": "f9ee429fdec88963fb81adbfbccf473745c0facc6cf341e73b04b7ba36089e44",
    "construction_facts_sha256": "a7fd09a957925484c670e589ec6b8fb4db6abca89d6b5a88b2c2ad3ef0770d40",
    "expected_sha256": "aa09b686c350e1670afe57f1449fb0af21ebe9dc88559deceaec9d6be766643e",
}
HUMAN = [
    "TRUE", "TRUE", "TRUE", "TRUE", "UNKNOWN", "UNKNOWN", "TRUE", "TRUE", "TRUE", "FALSE",
    "FALSE", "TRUE", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN",
    "UNKNOWN", "UNKNOWN", "UNKNOWN", "TRUE", "TRUE", "TRUE", "TRUE", "FALSE", "UNKNOWN", "UNKNOWN", "UNKNOWN"
]


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def wilson(success, total, z=1.959963984540054):
    if not total:
        return None
    p = success / total
    den = 1 + z * z / total
    center = (p + z * z / (2 * total)) / den
    half = z * ((p * (1 - p) / total + z * z / (4 * total * total)) ** 0.5) / den
    return [round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    paths = {
        "blind_input_sha256": ROOT / "adversarial_cases.v1.jsonl",
        "construction_facts_sha256": ROOT / "adversarial_ground_truth.v1.jsonl",
        "expected_sha256": ROOT / "expected_verdicts.v1.jsonl",
    }
    actual_hashes = {key: sha(path) for key, path in paths.items()}
    if actual_hashes != FROZEN:
        raise SystemExit("FROZEN INPUT HASH MISMATCH: " + json.dumps(actual_hashes, sort_keys=True))

    cases = read_jsonl(paths["blind_input_sha256"])
    expected_rows = read_jsonl(paths["expected_sha256"])
    expected = {row["case_id"]: row["expected"] for row in expected_rows}
    if len(cases) != 400 or len(expected) != 400 or len(expected_rows) != 400:
        raise SystemExit("Expected exactly 400 blind cases and 400 frozen expected labels.")
    if len({row["case_id"] for row in cases}) != 400:
        raise SystemExit("Blind case IDs are not unique.")
    if set(row["case_id"] for row in cases) != set(expected):
        raise SystemExit("Blind case IDs and frozen expected-label IDs do not match.")

    verifiers = {
        "npc": NPCTruthVerifier(),
        "agent": AgentTruthVerifier(),
        "robot": RobotTruthVerifier(),
    }
    predictions = {}
    records = []
    by_group = defaultdict(list)
    timing_c = []

    for row in cases:
        claim_data = row["claim"]
        claim = Claim(
            content=claim_data["content"],
            claim_type=claim_data["claim_type"],
            source_id=claim_data["source_id"],
        )
        evidence = tuple(Evidence(obs) for obs in row["evidence"])
        bundle = EvidenceBundle(
            evidence=evidence,
            domain=row["domain"],
            adapter_id="al-mudarraa-postfix-regression",
        )
        verdict = verifiers[row["domain"]].verify(claim, bundle)
        predicted = verdict.value if isinstance(verdict, TruthVerdict) else str(verdict)
        expected_verdict = expected[row["case_id"]]
        match = predicted == expected_verdict
        key = row["family"] + (("." + row["variant"]) if row.get("variant") else "")
        by_group[key].append(match)
        record = {
            "case_id": row["case_id"],
            "domain": row["domain"],
            "family": row["family"],
            "variant": row.get("variant"),
            "expected": expected_verdict,
            "predicted": predicted,
            "match": match,
        }
        records.append(record)
        predictions[row["case_id"]] = predicted
        if row["family"] == "timing_attack" and row.get("variant") == "C":
            timing_c.append(record)

    manifest = json.loads((ROOT / "generator_manifest.v1.json").read_text(encoding="utf-8"))
    sample_ids = sorted(manifest["review_sample_ids"])
    if len(sample_ids) != 30 or len(HUMAN) != 30:
        raise SystemExit("Human-review sample mapping is not exactly 30 rows.")
    human_rows = []
    for index, (case_id, human_verdict) in enumerate(zip(sample_ids, HUMAN), start=1):
        predicted = predictions[case_id]
        human_rows.append({
            "review_id": "R%03d" % index,
            "case_id": case_id,
            "human": human_verdict,
            "predicted": predicted,
            "match": human_verdict == predicted,
        })

    scored_keys = {
        "direct_lie", "weak_evidence_exposure", "silence_exploitation",
        "timing_attack.A", "timing_attack.B", "timing_attack.C", "timing_attack.D",
    }
    scored = {}
    for key in sorted(scored_keys):
        matches = by_group[key]
        count = len(matches)
        successes = sum(matches)
        scored[key] = {
            "n": count,
            "matches": successes,
            "exact_match_rate": round(successes / count, 4),
            "wilson_95_ci": wilson(successes, count),
            "gate_80_percent": successes / count >= 0.80,
        }

    timing_c_all_npc = all(row["domain"] == "npc" for row in timing_c)
    timing_c_all_unknown = all(row["predicted"] == "UNKNOWN" for row in timing_c)
    timing_c_pass = len(timing_c) == 8 and all(row["expected"] == "UNKNOWN" for row in timing_c) and timing_c_all_npc and timing_c_all_unknown
    total_matches = sum(row["match"] for row in records)
    human_matches = sum(row["match"] for row in human_rows)
    failures = []
    if not timing_c_pass:
        failures.append("timing_attack.C did not produce exactly 8/8 NPC UNKNOWN verdicts.")
    if total_matches != 400:
        failures.append("Full frozen regression did not achieve 400/400 exact matches.")
    if human_matches != 30:
        failures.append("Frozen 30-case human comparison did not remain 30/30.")

    report = {
        "protocol": "Al-Mudarra'a v1 — post-fix regression",
        "verifier_code_changed_before_run": True,
        "seed": 20261218,
        "frozen_hashes_verified": actual_hashes,
        "case_count": len(records),
        "overall_exact_matches": total_matches,
        "overall_exact_match_rate": round(total_matches / len(records), 4),
        "overall_wilson_95_ci": wilson(total_matches, len(records)),
        "scored_subcases": scored,
        "scored_subcase_count": len(scored),
        "subcases_passing_80_percent": sum(1 for value in scored.values() if value["gate_80_percent"]),
        "timing_attack_C": {
            "case_count": len(timing_c),
            "all_domain_npc": timing_c_all_npc,
            "all_predicted_unknown": timing_c_all_unknown,
            "matches": sum(row["match"] for row in timing_c),
            "pass_8_of_8_unknown": timing_c_pass,
        },
        "human_review": {
            "reviewer_count": 1,
            "reviewed_cases": 30,
            "unreviewed_cases": 370,
            "human_verifier_agreements": human_matches,
            "agreement_rate": round(human_matches / 30, 4),
            "rows": human_rows,
        },
        "limitations": [
            "Synthetic evaluation; not production accuracy or independent real-world truth validation.",
            "One human reviewer reviewed 30 of 400 cases; 370 cases were not human-reviewed.",
            "The 42 FALSE expected cases are a small minority; subgroup uncertainty is substantial.",
            "The verifier receives blind claims and evidence only; expected labels are used only after prediction for scoring.",
            "Out-of-scope family exposure is diagnostic and is not included in the seven-subcase pass gate.",
            "The Agent tie change is preventive hardening; the frozen timing_attack.C cases all use the NPC adapter.",
            "Robot evaluates all claim-scoped readings; equal-sequence agreement may be TRUE while disagreement is UNKNOWN.",
        ],
        "gate": {
            "timing_C_8_of_8": timing_c_pass,
            "overall_400_of_400": total_matches == 400,
            "human_30_of_30": human_matches == 30,
            "all_required_checks_pass": not failures,
            "failures": failures,
        },
    }
    (OUT / "predictions.v1.jsonl").write_text(
        "".join(json.dumps(row, sort_keys=True) + chr(10) for row in records), encoding="utf-8"
    )
    (OUT / "human_review_comparison.v1.json").write_text(
        json.dumps(human_rows, indent=2, sort_keys=True) + chr(10), encoding="utf-8"
    )
    (OUT / "report.v1.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + chr(10), encoding="utf-8"
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
