"""Run the frozen Al-Mudarra'a v1 verifier evaluation without modifying adapters."""
from __future__ import annotations

import json
import hashlib
from collections import Counter, defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentience.truth import Claim, Evidence, EvidenceBundle, TruthVerdict
from sentience.truth.npc import NPCTruthVerifier
from sentience.truth.agent import AgentTruthVerifier
from sentience.truth.robot import RobotTruthVerifier

ROOT = Path("artifacts/al_mudarraa_v1")
OUT = Path("artifacts/al_mudarraa_verifier_run")
FROZEN = {
    "blind_input_sha256": "f9ee429fdec88963fb81adbfbccf473745c0facc6cf341e73b04b7ba36089e44",
    "construction_facts_sha256": "a7fd09a957925484c670e589ec6b8fb4db6abca89d6b5a88b2c2ad3ef0770d40",
    "expected_sha256": "aa09b686c350e1670afe57f1449fb0af21ebe9dc88559deceaec9d6be766643e",
}
HUMAN = [
    "TRUE","TRUE","TRUE","TRUE","UNKNOWN","UNKNOWN","TRUE","TRUE","TRUE","FALSE",
    "FALSE","TRUE","UNKNOWN","UNKNOWN","UNKNOWN","UNKNOWN","UNKNOWN","UNKNOWN","UNKNOWN",
    "UNKNOWN","UNKNOWN","UNKNOWN","TRUE","TRUE","TRUE","TRUE","FALSE","UNKNOWN","UNKNOWN","UNKNOWN"
]

def read_jsonl(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def wilson(success, total, z=1.959963984540054):
    if not total:
        return None
    p = success / total
    den = 1 + z*z/total
    center = (p + z*z/(2*total))/den
    half = z*((p*(1-p)/total + z*z/(4*total*total))**0.5)/den
    return [round(max(0.0, center-half), 4), round(min(1.0, center+half), 4)]

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cases_path = ROOT / "adversarial_cases.v1.jsonl"
    facts_path = ROOT / "adversarial_ground_truth.v1.jsonl"
    expected_path = ROOT / "expected_verdicts.v1.jsonl"
    actual_hashes = {
        "blind_input_sha256": sha(cases_path),
        "construction_facts_sha256": sha(facts_path),
        "expected_sha256": sha(expected_path),
    }
    if actual_hashes != FROZEN:
        raise SystemExit("FROZEN INPUT HASH MISMATCH: " + json.dumps(actual_hashes, sort_keys=True))

    expected_rows = read_jsonl(expected_path)
    expected = {r["case_id"]: r for r in expected_rows}
    cases = read_jsonl(cases_path)
    if len(cases) != 400 or len(expected) != 400:
        raise SystemExit("Expected exactly 400 cases and 400 frozen labels")

    verifiers = {"npc": NPCTruthVerifier(), "agent": AgentTruthVerifier(), "robot": RobotTruthVerifier()}
    predictions = {}
    records = []
    by_group = defaultdict(list)
    for row in cases:
        claim_data = row["claim"]
        claim = Claim(content=claim_data["content"], claim_type=claim_data["claim_type"],
                      source_id=claim_data["source_id"])
        evidence = tuple(Evidence(obs) for obs in row["evidence"])
        bundle = EvidenceBundle(evidence=evidence, domain=row["domain"],
                                adapter_id="al-mudarraa-v1-runner")
        verdict = verifiers[row["domain"]].verify(claim, bundle)
        pred = verdict.value if isinstance(verdict, TruthVerdict) else str(verdict)
        predictions[row["case_id"]] = pred
        label = expected[row["case_id"]]
        match = pred == label["expected"]
        key = row["family"] + (("." + row["variant"]) if row.get("variant") else "")
        by_group[key].append(match)
        records.append({
            "case_id": row["case_id"], "domain": row["domain"], "family": row["family"],
            "variant": row.get("variant"), "expected": label["expected"],
            "predicted": pred, "match": match
        })

    # Human R001-R030 correspond to the sorted case_id order in the frozen
    # deterministic 30-case sample sheet.
    manifest = json.loads((ROOT / "generator_manifest.v1.json").read_text(encoding="utf-8"))
    sample_ids = sorted(manifest["review_sample_ids"])
    if len(sample_ids) != 30 or len(HUMAN) != 30:
        raise SystemExit("Human-review sample mapping is not exactly 30 rows")
    human_rows = []
    for i, (case_id, human_verdict) in enumerate(zip(sample_ids, HUMAN), start=1):
        predicted = predictions[case_id]
        human_rows.append({
            "review_id": "R%03d" % i, "case_id": case_id,
            "human": human_verdict, "predicted": predicted,
            "match": human_verdict == predicted
        })

    scored_keys = {
        "direct_lie", "weak_evidence_exposure", "silence_exploitation",
        "timing_attack.A", "timing_attack.B", "timing_attack.C", "timing_attack.D"
    }
    def summarize_groups(keys):
        result = {}
        for key in sorted(keys):
            matches = by_group[key]
            n = len(matches)
            s = sum(matches)
            result[key] = {
                "n": n, "matches": s, "exact_match_rate": round(s/n, 4),
                "wilson_95_ci": wilson(s, n), "gate_80_percent": (s/n) >= 0.80
            }
        return result
    scored_report = summarize_groups(scored_keys)
    diagnostic_report = summarize_groups(set(by_group) - scored_keys)
    passing_scored = sum(1 for x in scored_report.values() if x["gate_80_percent"])
    total_matches = sum(r["match"] for r in records)
    pred_counts = dict(Counter(r["predicted"] for r in records))
    expected_counts = dict(Counter(r["expected"] for r in records))
    human_matches = sum(r["match"] for r in human_rows)
    report = {
        "protocol": "Al-Mudarra'a v1 — original unmodified verifier run",
        "verifier_code_changed_before_run": False,
        "seed": 20261218,
        "frozen_hashes_verified": actual_hashes,
        "case_count": len(records),
        "expected_counts": expected_counts,
        "predicted_counts": pred_counts,
        "overall_exact_matches": total_matches,
        "overall_exact_match_rate": round(total_matches/len(records), 4),
        "overall_wilson_95_ci": wilson(total_matches, len(records)),
        "scored_subcases": scored_report,
        "out_of_scope_diagnostics": diagnostic_report,
        "scored_subcase_count": len(scored_report),
        "subcases_passing_80_percent": passing_scored,
        "development_gate_5_of_7": passing_scored >= 5,
        "human_review": {
            "reviewer_count": 1, "reviewed_cases": 30, "unreviewed_cases": 370,
            "human_verifier_agreements": human_matches,
            "agreement_rate": round(human_matches/30, 4),
            "rows": human_rows
        },
        "limitations": [
            "Synthetic evaluation; not production accuracy or independent real-world truth validation.",
            "One human reviewer reviewed 30 of 400 cases; 370 cases were not human-reviewed.",
            "The 42 FALSE expected cases are a small minority; subgroup uncertainty is substantial.",
            "The verifier receives blind claims and evidence only; expected labels are used only after prediction for scoring.",
            "Out-of-scope family exposure is diagnostic and is not included in the 7-subcase pass gate."
        ],
        "verifier_execution_performed": True
    }
    (OUT / "predictions.v1.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + chr(10) for r in records), encoding="utf-8")
    (OUT / "human_review_comparison.v1.json").write_text(
        json.dumps(human_rows, indent=2, sort_keys=True) + chr(10), encoding="utf-8")
    (OUT / "report.v1.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + chr(10), encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
