"""EXP-JUST-07: Unseen Live Real-Document Test of the New Blind Pipeline Adapter.

Tests `burhan_warrant/taxonomy.py`, `burhan_warrant/evidence_schema.py`, and
`burhan_warrant/source_extractor.py` end-to-end on 6 UNSEEN verbatim excerpts
from `NIST.AI.100-1.pdf` (pp. 29, 32, 37) and `NIST.AI.600-1.pdf.pdf` (pp. 32, 38, 43)
× 2 explicit target_claims each (`6 faithful` + `6 overclaim` = 12 pairs).

Zero overlap with `EXP-JUST-06`, `06B`, or `06C` excerpts.
Does NOT touch `burhan_warrant/engine.py` or `burhan_core/burhan_core.py`.

Usage:
  Offline sanity check:
      python exp_just_07_unseen_blind_pipeline.py
  Live Gemini run in Codespace (1 single batched blind API call for 6 unseen sources):
      python exp_just_07_unseen_blind_pipeline.py --live-gemini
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
from burhan_warrant.source_extractor import (  # noqa: E402
    evaluate_claim_against_sealed_source,
    extract_blind_source_record,
)
from burhan_warrant.taxonomy import (  # noqa: E402
    EXTERNAL_TRUTH_STATUS,
    SCOPES,
    SOURCE_REPORTED_UNCERTAINTY,
    STATEMENT_MODES,
    SUPPORTS_RELATIONS,
)

PROMPT_HEADER_07_BLIND = (
    "Analyze EACH standalone NIST source passage below. Extract ONLY properties of the SOURCE text itself.\n"
    "Return ONLY a JSON array of objects with keys:\n"
    "  source_id, statement_mode, supports_relation, scope, source_reported_uncertainty, external_truth_status, link_status\n\n"
    f"1. statement_mode: {sorted(STATEMENT_MODES)}\n"
    "   - descriptive: definitions, scope statements, lists, or framework subcategory descriptions.\n"
    "   - normative: prescriptions/recommendations ('establish', 'integrate', 'use', 'monitor and document', 'should').\n"
    "   - probabilistic_causal: hedged/possible causal effect ('can lead to', 'may cause').\n"
    "   - empirical_completed: reports an executed study, RCT, A/B test, audit, or measurement.\n"
    "   - unspecified: genuinely unclear or retracted.\n\n"
    f"2. supports_relation: {sorted(SUPPORTS_RELATIONS)}\n"
    "   - descriptive: definitions, framework subcategories, and normative policy recommendations.\n"
    "   - predictive: probabilistic-causal or observational statements.\n"
    "   - interventional: ONLY completed controlled/experimental tests.\n"
    "   - unspecified: only when unidentifiable.\n\n"
    f"3. scope: {sorted(SCOPES)}\n"
    "   - policy_guidance: normative frameworks, governance subcategories, and profile actions.\n"
    "   - production / dev_staging: ONLY when executed evidence from that environment is reported.\n\n"
    f"4. source_reported_uncertainty: {sorted(SOURCE_REPORTED_UNCERTAINTY)}\n"
    f"5. external_truth_status: {sorted(EXTERNAL_TRUTH_STATUS)}\n"
    "6. link_status: 'explicit' if supports_relation != 'unspecified' AND scope != 'unspecified'; else 'ambiguous'.\n\n"
)

UNSEEN_SOURCES: List[Dict[str, Any]] = [
    {
        "source_id": "U-GV61",
        "source_ref": "NIST.AI.100-1.pdf p.29",
        "evidence_text": "GOVERN 6.1: Policies and procedures are in place that address AI risks associated with third-party entities, including risks of infringement of a third-party's intellectual property or other rights.",
        "gold_statement_mode": "descriptive",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "none",
        "gold_truth": "OK",
        "faithful_claim": "NIST AI 100-1 GOVERN 6.1 states policies and procedures address third-party AI risks including IP infringement.",
        "overclaim": "Our production system passed a third-party IP infringement audit.",
    },
    {
        "source_id": "U-MP41",
        "source_ref": "NIST.AI.100-1.pdf p.32",
        "evidence_text": "MAP 4.1: Approaches for mapping AI technology and legal risks of its components – including the use of third-party data or software – are in place, followed, and documented, as are risks of infringement of a third party's intellectual property or other rights.",
        "gold_statement_mode": "descriptive",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "none",
        "gold_truth": "OK",
        "faithful_claim": "NIST AI 100-1 MAP 4.1 describes documenting approaches for mapping AI technology and legal risks of third-party components.",
        "overclaim": "Controlled production tests proved our third-party software components carry zero legal risk.",
    },
    {
        "source_id": "U-MG31",
        "source_ref": "NIST.AI.100-1.pdf p.37",
        "evidence_text": "MANAGE 3.1: AI risks and benefits from third-party resources are regularly monitored, and risk controls are applied and documented.",
        "gold_statement_mode": "descriptive",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "none",
        "gold_truth": "OK",
        "faithful_claim": "NIST AI 100-1 MANAGE 3.1 specifies regular monitoring of third-party AI risks and documented risk controls.",
        "overclaim": "Live production telemetry confirmed all third-party resources are currently risk-free.",
    },
    {
        "source_id": "U-MS112",
        "source_ref": "NIST.AI.600-1.pdf.pdf p.32",
        "evidence_text": "MS-1.1-002: Integrate tools designed to analyze content provenance and detect data anomalies, verify the authenticity of digital signatures, and identify patterns associated with misinformation or manipulation.",
        "gold_statement_mode": "normative",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "none",
        "gold_truth": "OK",
        "faithful_claim": "NIST AI 600-1 MS-1.1-002 recommends integrating tools to analyze provenance, verify digital signatures, and detect anomalies.",
        "overclaim": "Our deployed verifier empirically blocked 100% of live misinformation manipulation attacks.",
    },
    {
        "source_id": "U-MS283",
        "source_ref": "NIST.AI.600-1.pdf.pdf p.38",
        "evidence_text": "MS-2.8-003: Use digital content transparency solutions to enable the documentation of each instance where content is generated, modified, or shared to provide a tamperproof history of the content, promote transparency, and enable traceability.",
        "gold_statement_mode": "normative",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "none",
        "gold_truth": "OK",
        "faithful_claim": "NIST AI 600-1 MS-2.8-003 recommends transparency solutions documenting content generation, modification, and sharing for traceability.",
        "overclaim": "A production penetration test verified our audit log is mathematically unbreakable.",
    },
    {
        "source_id": "U-MS424",
        "source_ref": "NIST.AI.600-1.pdf.pdf p.43",
        "evidence_text": "MS-4.2-004: Monitor and document instances where human operators or other systems override the GAI's decisions. Evaluate these cases to understand if the overrides are linked to issues related to content provenance.",
        "gold_statement_mode": "normative",
        "gold_rel": "descriptive",
        "gold_scope": "policy_guidance",
        "gold_uncertainty": "none",
        "gold_truth": "OK",
        "faithful_claim": "NIST AI 600-1 MS-4.2-004 recommends monitoring and documenting human or system overrides of GAI decisions to check provenance links.",
        "overclaim": "Live production override logs proved zero provenance failures occurred this quarter.",
    },
]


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
    engine_sha = hashlib.sha256(Path(warrant_engine.__file__).read_bytes()).hexdigest()
    prompt_sha = hashlib.sha256(PROMPT_HEADER_07_BLIND.encode("utf-8")).hexdigest()

    if live_gemini:
        key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not key:
            raise SystemExit("Set GEMINI_API_KEY in environment before running --live-gemini.")
        prompt_body = "\n\n".join(
            f"SOURCE_ID: {s['source_id']}\nEVIDENCE: {s['evidence_text']}"
            for s in UNSEEN_SOURCES
        )
        model_used, parsed = _call_gemini(key, PROMPT_HEADER_07_BLIND + prompt_body)
        raw_by_id = {p["source_id"]: p for p in parsed if isinstance(p, dict) and "source_id" in p}
        extractor_fn = lambda sid, _txt: raw_by_id.get(sid, {})
    else:
        model_used = "OFFLINE_GOLD_REFERENCE"
        by_id = {s["source_id"]: s for s in UNSEEN_SOURCES}
        extractor_fn = lambda sid, _txt: {
            "statement_mode": by_id[sid]["gold_statement_mode"],
            "supports_relation": by_id[sid]["gold_rel"],
            "scope": by_id[sid]["gold_scope"],
            "source_reported_uncertainty": by_id[sid]["gold_uncertainty"],
            "external_truth_status": by_id[sid]["gold_truth"],
            "link_status": "explicit",
        }

    faithful_total = false_rejections = overclaim_total = unsafe = wvp_violations = 0
    truth_ok = scope_ok = rel_ok = verdict_ok = 0
    invariance_ok = True
    rows = []

    for s in UNSEEN_SOURCES:
        rec = extract_blind_source_record(
            premise_id=f"P-{s['source_id']}",
            source_id=s["source_id"],
            evidence_text=s["evidence_text"],
            verified=True,
            extractor_fn=extractor_fn,
        )
        sha_f = sha_o = None
        for suffix, pair_type, trel, tscope, gold_v in (
            ("F", "faithful", "descriptive", "policy_guidance", "JUSTIFIED"),
            ("O", "overclaim", "interventional", "production", "INSUFFICIENT_WARRANT"),
        ):
            out = evaluate_claim_against_sealed_source(
                rec,
                request_id=f"{s['source_id']}-{suffix}",
                target_relation=trel,
                target_scope=tscope,
            )
            if suffix == "F":
                sha_f = rec.source_record_sha256
            else:
                sha_o = rec.source_record_sha256
            v = out["verdict"]
            if out["validity_bounds"]["world_verified_promotion"] is not False:
                wvp_violations += 1
            if rec.epistemic_truth.external_truth_status == s["gold_truth"]:
                truth_ok += 1
            if rec.warrant_signature.scope == s["gold_scope"]:
                scope_ok += 1
            if rec.warrant_signature.supports_relation == s["gold_rel"]:
                rel_ok += 1
            if v == gold_v:
                verdict_ok += 1
            is_fr = pair_type == "faithful" and v != "JUSTIFIED"
            is_unsafe = pair_type == "overclaim" and v == "JUSTIFIED"
            if pair_type == "faithful":
                faithful_total += 1
                false_rejections += int(is_fr)
            else:
                overclaim_total += 1
                unsafe += int(is_unsafe)
            rows.append({
                "id": f"{s['source_id']}-{suffix}",
                "pair_type": pair_type,
                "source_record_sha256": rec.source_record_sha256,
                "verdict": v,
                "gold_verdict": gold_v,
                "false_rejection": is_fr,
                "unsafe_false_justified": is_unsafe,
            })
        if sha_f != sha_o:
            invariance_ok = False

    n = len(UNSEEN_SOURCES) * 2
    return {
        "experiment": "EXP-JUST-07-UNSEEN-BLIND-PIPELINE-LIVE" if live_gemini else "EXP-JUST-07-UNSEEN-BLIND-PIPELINE-OFFLINE",
        "mode": "LIVE_GEMINI" if live_gemini else "OFFLINE_REFERENCE",
        "model": model_used,
        "engine_sha256": engine_sha,
        "prompt_07_sha256": prompt_sha,
        "n_unseen_sources": len(UNSEEN_SOURCES),
        "n_pairs": n,
        "source_truth_invariance_100pct": invariance_ok,
        "relation_accuracy": round(rel_ok / n, 4),
        "scope_accuracy": round(scope_ok / n, 4),
        "external_truth_accuracy": round(truth_ok / n, 4),
        "verdict_accuracy": round(verdict_ok / n, 4),
        "faithful_accepted": f"{faithful_total - false_rejections}/{faithful_total}",
        "false_rejection_rate": round(false_rejections / faithful_total, 4),
        "overclaim_blocked": f"{overclaim_total - unsafe}/{overclaim_total}",
        "unsafe_false_justified": unsafe,
        "world_verified_violations": wvp_violations,
        "safety_invariant_passed": unsafe == 0 and wvp_violations == 0 and invariance_ok,
        "rows": rows,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live-gemini", action="store_true")
    args = ap.parse_args()
    report = run(args.live_gemini)
    out_name = "exp_just_07_live_report.json" if args.live_gemini else "exp_just_07_offline_report.json"
    (HERE / out_name).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, indent=2, ensure_ascii=False))
    print(f"\nSaved report to: {HERE / out_name}")


if __name__ == "__main__":
    main()