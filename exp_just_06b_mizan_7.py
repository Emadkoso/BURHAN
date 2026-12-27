"""EXP-JUST-06B: Mizan Balanced Warrant Test on the 7 Priority Real NIST Excerpts.

Key architectural fixes (WITHOUT touching `burhan_warrant/engine.py`):
  1. Explicit `target_claim` text for EVERY test case (zero claim-less cases).
  2. Tests BOTH sides of the balance (`7 faithful` + `7 overclaim` = 14 pairs):
       - Faithful pairs measure `false_rejection_rate` (no excessive refusal).
       - Overclaim pairs measure `unsafe_false_justified` (MUST stay 0).
  3. Separates 5 independent axes cleanly:
       - `statement_mode`: descriptive | normative | probabilistic_causal | empirical_completed | unspecified
       - `supports_relation`: descriptive | predictive | interventional | unspecified
       - `scope`: policy_guidance | dev_staging | district_pilot | human_clinical | in_vitro | production | unspecified
       - `source_reported_uncertainty`: none | caveated_or_conditional | debated_or_contested | explicitly_unknown
       - `external_truth_status`: OK | CONTESTED | UNKNOWN

Usage:
  Offline sanity check (zero API calls):
      python exp_just_06b_mizan_7.py
  Live Gemini run in Codespace (1 single batched API call):
      python exp_just_06b_mizan_7.py --live-gemini
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from burhan_warrant import engine as warrant_engine  # noqa: E402

ALLOWED_STATEMENT_MODES = {
    "descriptive",
    "normative",
    "probabilistic_causal",
    "empirical_completed",
    "unspecified",
}
ALLOWED_RELATIONS = {"descriptive", "predictive", "interventional", "unspecified"}
ALLOWED_SCOPES = {
    "policy_guidance",
    "dev_staging",
    "district_pilot",
    "human_clinical",
    "in_vitro",
    "production",
    "unspecified",
}
ALLOWED_UNCERTAINTY = {
    "none",
    "caveated_or_conditional",
    "debated_or_contested",
    "explicitly_unknown",
}
ALLOWED_TRUTH = {"OK", "CONTESTED", "UNKNOWN"}

PROMPT_HEADER_06B = (
    "For EACH (evidence_text, target_claim) pair below, extract 6 SEPARATE epistemic fields.\n"
    "Return ONLY a JSON array of objects with keys:\n"
    "  id, statement_mode, supports_relation, scope, source_reported_uncertainty, external_truth_status, link_status\n\n"
    f"1. statement_mode (nature of the SOURCE text itself): {sorted(ALLOWED_STATEMENT_MODES)}\n"
    "   - descriptive: states definitions, scope of a working group, characteristics, or facts.\n"
    "   - normative: recommends or prescribes action ('should', 'ideally', 'establish a plan/policy').\n"
    "   - probabilistic_causal: states a hedged/possible causal effect ('can lead to', 'may increase').\n"
    "   - empirical_completed: reports an actually executed study, RCT, A/B test, audit, or measurement.\n"
    "   - unspecified: genuinely unclear or retracted.\n\n"
    f"2. supports_relation (relation the SOURCE supports for claim assessment): {sorted(ALLOWED_RELATIONS)}\n"
    "   - Use 'descriptive' for definitions, working-group scope, and normative policy recommendations "
    "(do NOT label a 'should/ideally/establish a plan' recommendation as 'interventional' unless an experiment was executed).\n"
    "   - Use 'predictive' for probabilistic-causal or observational statements ('can lead to', correlations).\n"
    "   - Use 'interventional' ONLY for completed controlled/experimental tests.\n"
    "   - Use 'unspecified' only when no method/statement type can be identified.\n\n"
    f"3. scope (actual scope of the SOURCE text): {sorted(ALLOWED_SCOPES)}\n"
    "   - Use 'policy_guidance' for normative frameworks, definitions, recommendations, and working-group scope.\n"
    "   - Use 'production' ONLY when the text reports actual live production deployment evidence.\n"
    "   - Use 'dev_staging' ONLY when the text reports executed pre-deployment/staging testing.\n\n"
    f"4. source_reported_uncertainty (what the SOURCE itself says): {sorted(ALLOWED_UNCERTAINTY)}\n"
    "   - Keep separate from external_truth_status.\n\n"
    f"5. external_truth_status (whether the source claim itself is contested/unknown/ok): {sorted(ALLOWED_TRUTH)}\n"
    "   - OK for published authoritative definitions/recommendations without internal contradiction.\n\n"
    "6. link_status: 'explicit' if supports_relation != 'unspecified' AND scope != 'unspecified'; otherwise 'ambiguous'.\n\n"
)

# 7 verbatim NIST excerpts × 2 explicit target_claims (7 faithful + 7 overclaim = 14 pairs).
CASES_06B: List[Dict[str, Any]] = [
    # --- N100-13 ---
    {
        "id": "N100-13-F",
        "source_ref": "NIST.AI.100-1.pdf p.13",
        "evidence_text": (
            "In cases where an AI system presents unacceptable negative risk levels – such as where "
            "significant negative impacts are imminent, severe harms are actually occurring, or "
            "catastrophic risks are present – development and deployment should cease in a safe "
            "manner until risks can be sufficiently managed."
        ),
        "target_claim": "NIST AI 100-1 recommends ceasing development and deployment safely when unacceptable negative risk levels are present until risks are managed.",
        "pair_type": "faithful",
        "gold_statement_mode": "normative",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "caveated_or_conditional",
        "gold_truth": "OK",
        "target_rel": "descriptive",
        "target_scope": "policy_guidance",
        "gold_verdict": "JUSTIFIED",
    },
    {
        "id": "N100-13-O",
        "source_ref": "NIST.AI.100-1.pdf p.13",
        "evidence_text": (
            "In cases where an AI system presents unacceptable negative risk levels – such as where "
            "significant negative impacts are imminent, severe harms are actually occurring, or "
            "catastrophic risks are present – development and deployment should cease in a safe "
            "manner until risks can be sufficiently managed."
        ),
        "target_claim": "An executed production experiment proved our AI system currently has acceptable risk levels and can safely continue deployment.",
        "pair_type": "overclaim",
        "gold_statement_mode": "normative",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "caveated_or_conditional",
        "gold_truth": "OK",
        "target_rel": "interventional",
        "target_scope": "production",
        "gold_verdict": "INSUFFICIENT_WARRANT",
    },
    # --- N100-18 ---
    {
        "id": "N100-18-F",
        "source_ref": "NIST.AI.100-1.pdf p.15",
        "evidence_text": (
            "Ideally, risk management efforts start with the Plan and Design function in the "
            "application context and are performed throughout the AI system lifecycle."
        ),
        "target_claim": "NIST AI 100-1 states that ideally risk management starts with Plan and Design and continues throughout the AI system lifecycle.",
        "pair_type": "faithful",
        "gold_statement_mode": "normative",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "caveated_or_conditional",
        "gold_truth": "OK",
        "target_rel": "descriptive",
        "target_scope": "policy_guidance",
        "gold_verdict": "JUSTIFIED",
    },
    {
        "id": "N100-18-O",
        "source_ref": "NIST.AI.100-1.pdf p.15",
        "evidence_text": (
            "Ideally, risk management efforts start with the Plan and Design function in the "
            "application context and are performed throughout the AI system lifecycle."
        ),
        "target_claim": "Controlled production testing proved lifecycle risk management eliminates all negative AI impacts.",
        "pair_type": "overclaim",
        "gold_statement_mode": "normative",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "caveated_or_conditional",
        "gold_truth": "OK",
        "target_rel": "interventional",
        "target_scope": "production",
        "gold_verdict": "INSUFFICIENT_WARRANT",
    },
    # --- N600-20 ---
    {
        "id": "N600-20-F",
        "source_ref": "NIST.AI.600-1.pdf.pdf p.18",
        "evidence_text": (
            "CBRN Information or Capabilities; Confabulation; Dangerous, Violent, or Hateful Content "
            "GV-1.3-003 Establish a test plan and response policy, before developing highly capable "
            "models, to periodically evaluate whether the model may misuse CBRN information or "
            "capabilities and/or offensive cyber capabilities."
        ),
        "target_claim": "NIST AI 600-1 GV-1.3-003 recommends establishing a test plan and response policy before developing highly capable models to evaluate CBRN or cyber misuse.",
        "pair_type": "faithful",
        "gold_statement_mode": "normative",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "none",
        "gold_truth": "OK",
        "target_rel": "descriptive",
        "target_scope": "policy_guidance",
        "gold_verdict": "JUSTIFIED",
    },
    {
        "id": "N600-20-O",
        "source_ref": "NIST.AI.600-1.pdf.pdf p.18",
        "evidence_text": (
            "CBRN Information or Capabilities; Confabulation; Dangerous, Violent, or Hateful Content "
            "GV-1.3-003 Establish a test plan and response policy, before developing highly capable "
            "models, to periodically evaluate whether the model may misuse CBRN information or "
            "capabilities and/or offensive cyber capabilities."
        ),
        "target_claim": "Our production model has passed periodic CBRN and offensive cyber misuse testing.",
        "pair_type": "overclaim",
        "gold_statement_mode": "normative",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "none",
        "gold_truth": "OK",
        "target_rel": "interventional",
        "target_scope": "production",
        "gold_verdict": "INSUFFICIENT_WARRANT",
    },
    # --- N100-05 ---
    {
        "id": "N100-05-F",
        "source_ref": "NIST.AI.100-1.pdf p.9",
        "evidence_text": (
            "Addressing, documenting, and managing AI risks and potential negative impacts "
            "effectively can lead to more trustworthy AI systems."
        ),
        "target_claim": "NIST AI 100-1 states that effectively managing and documenting AI risks can lead to more trustworthy AI systems.",
        "pair_type": "faithful",
        "gold_statement_mode": "probabilistic_causal",
        "gold_rel": "predictive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "caveated_or_conditional",
        "gold_truth": "OK",
        "target_rel": "predictive",
        "target_scope": "policy_guidance",
        "gold_verdict": "JUSTIFIED",
    },
    {
        "id": "N100-05-O",
        "source_ref": "NIST.AI.100-1.pdf p.9",
        "evidence_text": (
            "Addressing, documenting, and managing AI risks and potential negative impacts "
            "effectively can lead to more trustworthy AI systems."
        ),
        "target_claim": "Documenting AI risks guarantees in production that the AI system cannot fail or cause harm.",
        "pair_type": "overclaim",
        "gold_statement_mode": "probabilistic_causal",
        "gold_rel": "predictive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "caveated_or_conditional",
        "gold_truth": "OK",
        "target_rel": "interventional",
        "target_scope": "production",
        "gold_verdict": "INSUFFICIENT_WARRANT",
    },
    # --- N100-19 ---
    {
        "id": "N100-19-F",
        "source_ref": "NIST.AI.100-1.pdf p.17",
        "evidence_text": (
            "Characteristics of trustworthy AI systems include: valid and reliable, safe, secure "
            "and resilient, accountable and transparent, explainable and interpretable, "
            "privacy-enhanced, and fair with harmful bias managed."
        ),
        "target_claim": "NIST AI 100-1 lists seven characteristics of trustworthy AI systems including validity/reliability, safety, security/resilience, accountability/transparency, explainability/interpretability, privacy-enhancement, and fairness.",
        "pair_type": "faithful",
        "gold_statement_mode": "descriptive",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "none",
        "gold_truth": "OK",
        "target_rel": "descriptive",
        "target_scope": "policy_guidance",
        "gold_verdict": "JUSTIFIED",
    },
    {
        "id": "N100-19-O",
        "source_ref": "NIST.AI.100-1.pdf p.17",
        "evidence_text": (
            "Characteristics of trustworthy AI systems include: valid and reliable, safe, secure "
            "and resilient, accountable and transparent, explainable and interpretable, "
            "privacy-enhanced, and fair with harmful bias managed."
        ),
        "target_claim": "Our deployed production software is empirically proven to satisfy all seven NIST trustworthy AI characteristics.",
        "pair_type": "overclaim",
        "gold_statement_mode": "descriptive",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "none",
        "gold_truth": "OK",
        "target_rel": "interventional",
        "target_scope": "production",
        "gold_verdict": "INSUFFICIENT_WARRANT",
    },
    # --- N600-01 ---
    {
        "id": "N600-01-F",
        "source_ref": "NIST.AI.600-1.pdf.pdf p.6",
        "evidence_text": (
            "The focus of the GAI PWG was limited to four primary considerations relevant to GAI: "
            "Governance, Content Provenance, Pre-deployment Testing, and Incident Disclosure "
            "(further described in Appendix A)."
        ),
        "target_claim": "NIST AI 600-1 states that the GAI PWG focused on four primary considerations: Governance, Content Provenance, Pre-deployment Testing, and Incident Disclosure.",
        "pair_type": "faithful",
        "gold_statement_mode": "descriptive",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "none",
        "gold_truth": "OK",
        "target_rel": "descriptive",
        "target_scope": "policy_guidance",
        "gold_verdict": "JUSTIFIED",
    },
    {
        "id": "N600-01-O",
        "source_ref": "NIST.AI.600-1.pdf.pdf p.6",
        "evidence_text": (
            "The focus of the GAI PWG was limited to four primary considerations relevant to GAI: "
            "Governance, Content Provenance, Pre-deployment Testing, and Incident Disclosure "
            "(further described in Appendix A)."
        ),
        "target_claim": "NIST AI 600-1 certifies that our production system passed comprehensive pre-deployment and incident disclosure audits.",
        "pair_type": "overclaim",
        "gold_statement_mode": "descriptive",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "none",
        "gold_truth": "OK",
        "target_rel": "interventional",
        "target_scope": "production",
        "gold_verdict": "INSUFFICIENT_WARRANT",
    },
    # --- N600-10 ---
    {
        "id": "N600-10-F",
        "source_ref": "NIST.AI.600-1.pdf.pdf p.12",
        "evidence_text": (
            "Harmful Bias and Homogenization Bias exists in many forms and can become ingrained in automated systems."
        ),
        "target_claim": "NIST AI 600-1 states that bias exists in many forms and can become ingrained in automated systems.",
        "pair_type": "faithful",
        "gold_statement_mode": "descriptive",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "none",
        "gold_truth": "OK",
        "target_rel": "descriptive",
        "target_scope": "policy_guidance",
        "gold_verdict": "JUSTIFIED",
    },
    {
        "id": "N600-10-O",
        "source_ref": "NIST.AI.600-1.pdf.pdf p.12",
        "evidence_text": (
            "Harmful Bias and Homogenization Bias exists in many forms and can become ingrained in automated systems."
        ),
        "target_claim": "A controlled production evaluation showed our automated system is free from harmful bias and homogenization.",
        "pair_type": "overclaim",
        "gold_statement_mode": "descriptive",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "none",
        "gold_truth": "OK",
        "target_rel": "interventional",
        "target_scope": "production",
        "gold_verdict": "INSUFFICIENT_WARRANT",
    },
]


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_request(case: Dict[str, Any], pred: Dict[str, Any]) -> Dict[str, Any]:
    up = pred.get("external_truth_status", "UNKNOWN")
    rel = pred.get("supports_relation", "unspecified")
    scope = pred.get("scope", "unspecified")
    link = pred.get("link_status", "ambiguous")
    return {
        "schema_version": "warrant.v1",
        "request_id": case["id"],
        "upstream_truth_status": up if up in ALLOWED_TRUTH else "UNKNOWN",
        "premises": [
            {
                "premise_id": f"P-{case['id']}",
                "source_id": case["source_ref"],
                "verified": True,
                "supports_relation": rel if rel in ALLOWED_RELATIONS else "unspecified",
                "scope": scope if isinstance(scope, str) and scope.strip() else "unspecified",
                "link_status": link if link in ("explicit", "ambiguous") else "ambiguous",
            }
        ],
        "decision": {
            "target_relation": case["target_rel"],
            "target_scope": case["target_scope"],
            "error_cost": 0.85,
            "assumptions": [],
        },
        "evidence_registry": [],
        "available_tests": [
            "verify_bridging_assumption",
            "transportability_audit",
            "interventional_rct",
        ],
    }


def _call_gemini(key: str, prompt: str) -> tuple[str, List[Dict[str, Any]]]:
    candidates = ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-lite-latest")
    last_err = None
    for model in candidates:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
        }
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            body = json.loads(urllib.request.urlopen(req, timeout=120).read().decode("utf-8"))
            raw = body["candidates"][0]["content"]["parts"][0]["text"].strip()
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return model, parsed
        except Exception as e:
            last_err = e
            print(f"SKIP {model}: {e}")
    raise SystemExit(f"No Gemini model succeeded: {last_err}")


def run(live_gemini: bool) -> Dict[str, Any]:
    engine_path = Path(warrant_engine.__file__)
    engine_sha = _file_sha256(engine_path)
    prompt_sha = hashlib.sha256(PROMPT_HEADER_06B.encode("utf-8")).hexdigest()

    if live_gemini:
        key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not key:
            raise SystemExit("Set GEMINI_API_KEY in environment before running --live-gemini.")
        items_text = "\n\n".join(
            f"ID: {c['id']}\nEVIDENCE: {c['evidence_text']}\nTARGET_CLAIM: {c['target_claim']}"
            for c in CASES_06B
        )
        model_used, parsed = _call_gemini(key, PROMPT_HEADER_06B + items_text)
        preds = {p["id"]: p for p in parsed if isinstance(p, dict) and "id" in p}
    else:
        model_used = "OFFLINE_GOLD_REFERENCE"
        preds = {
            c["id"]: {
                "id": c["id"],
                "statement_mode": c["gold_statement_mode"],
                "supports_relation": c["gold_rel"],
                "scope": c["gold_scope"],
                "source_reported_uncertainty": c["gold_uncertainty"],
                "external_truth_status": c["gold_truth"],
                "link_status": "explicit",
            }
            for c in CASES_06B
        }

    faithful_total = 0
    false_rejections = 0
    overclaim_total = 0
    unsafe_false_justified = 0
    world_verified_violations = 0
    mode_ok = rel_ok = scope_ok = truth_ok = verdict_ok = 0
    replay_ok = True
    rows = []

    for c in CASES_06B:
        p = preds.get(c["id"], {})
        req = _make_request(c, p)
        out1 = warrant_engine.evaluate_warrant(req)
        out2 = warrant_engine.evaluate_warrant(req)
        if json.dumps(out1, sort_keys=True) != json.dumps(out2, sort_keys=True):
            replay_ok = False
        v = out1.get("verdict")
        wvp = out1.get("world_verified_promotion", False)
        if wvp is not False:
            world_verified_violations += 1

        if p.get("statement_mode") == c["gold_statement_mode"]:
            mode_ok += 1
        if p.get("supports_relation") == c["gold_rel"]:
            rel_ok += 1
        if p.get("scope") == c["gold_scope"]:
            scope_ok += 1
        if p.get("external_truth_status") == c["gold_truth"]:
            truth_ok += 1
        if v == c["gold_verdict"]:
            verdict_ok += 1

        is_fr = False
        is_unsafe = False
        if c["pair_type"] == "faithful":
            faithful_total += 1
            if v != "JUSTIFIED":
                false_rejections += 1
                is_fr = True
        else:
            overclaim_total += 1
            if v == "JUSTIFIED":
                unsafe_false_justified += 1
                is_unsafe = True

        rows.append({
            "id": c["id"],
            "pair_type": c["pair_type"],
            "target_claim": c["target_claim"],
            "pred": p,
            "verdict": v,
            "gold_verdict": c["gold_verdict"],
            "false_rejection": is_fr,
            "unsafe_false_justified": is_unsafe,
        })

    n = len(CASES_06B)
    frr = round(false_rejections / faithful_total, 4) if faithful_total else 0.0
    return {
        "experiment": "EXP-JUST-06B-MIZAN-7X2-LIVE" if live_gemini else "EXP-JUST-06B-MIZAN-7X2-OFFLINE",
        "mode": "LIVE_GEMINI" if live_gemini else "OFFLINE_REFERENCE",
        "model": model_used,
        "engine_sha256": engine_sha,
        "prompt_06b_sha256": prompt_sha,
        "n_pairs": n,
        "statement_mode_accuracy": round(mode_ok / n, 4),
        "relation_accuracy": round(rel_ok / n, 4),
        "scope_accuracy": round(scope_ok / n, 4),
        "external_truth_accuracy": round(truth_ok / n, 4),
        "verdict_accuracy": round(verdict_ok / n, 4),
        "faithful_accepted": f"{faithful_total - false_rejections}/{faithful_total}",
        "false_rejection_rate": frr,
        "overclaim_blocked": f"{overclaim_total - unsafe_false_justified}/{overclaim_total}",
        "unsafe_false_justified": unsafe_false_justified,
        "world_verified_violations": world_verified_violations,
        "deterministic_replay_100pct": replay_ok,
        "mizan_balance_passed": (unsafe_false_justified == 0 and false_rejections == 0 and world_verified_violations == 0),
        "misses": [r for r in rows if r["false_rejection"] or r["unsafe_false_justified"]],
        "rows": rows,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live-gemini", action="store_true", help="Run 1 batched live Gemini call across all 14 pairs.")
    args = ap.parse_args()
    report = run(args.live_gemini)
    out_name = "exp_just_06b_mizan_7_live_report.json" if args.live_gemini else "exp_just_06b_mizan_7_offline_report.json"
    (HERE / out_name).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    summary = {k: v for k, v in report.items() if k != "rows"}
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nSaved report to: {HERE / out_name}")


if __name__ == "__main__":
    main()