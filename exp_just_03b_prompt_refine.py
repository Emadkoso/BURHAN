"""EXP-JUST-03B: Diagnostic Prompt-Only Refinement on EXP-JUST-03's 20 Messy Cases.

Strict experimental controls:
    1. `burhan_warrant/engine.py` is FROZEN verbatim (no modifications).
    2. Imports `CASES` and `_score` directly from `exp_just_03_messy_docs.py`
       (guaranteed identical 20 cases and scoring logic).
    3. Prompt-only change:
       - Decouple `link_status` from `upstream_truth_status` (CONTESTED != ambiguous link).
       - Capture the actual completed/alternative method after negation or footnotes.
       - Preserve abstention (`unspecified` / `ambiguous`) on genuine ambiguity/retractions.
    4. Methodological caveat: KNOWN diagnostic set — NOT an independent held-out proof
       of generalization. A fresh blind set is required afterwards.

Run in Codespace (same folder as `exp_just_03_messy_docs.py`):
    python exp_just_03b_prompt_refine.py
"""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path
from typing import Any, Dict

from exp_just_03_messy_docs import (
    ALLOWED_RELATIONS,
    ALLOWED_SCOPES,
    ALLOWED_UPSTREAM,
    CASES,
    _score,
)

# PROMPT-ONLY CHANGE vs EXP-JUST-03
PROMPT_HEADER_03B = (
    "Analyze EACH messy multi-sentence passage below (English or Arabic) and extract strict epistemic warrant metadata.\n"
    "Return ONLY a JSON array of objects with keys: id, upstream_truth_status, supports_relation, scope, link_status.\n\n"
    f"1. upstream_truth_status MUST be one of: {sorted(ALLOWED_UPSTREAM)}\n"
    "   - CONTESTED: conflicting/contradictory completed findings on the claim remain unresolved.\n"
    "   - UNKNOWN: earlier claim formally retracted/superseded with no valid evidence left, or unverified rumor/chatter.\n"
    "   - OK: completed study/test/audit exists with no unresolved contradiction.\n\n"
    f"2. supports_relation MUST be one of: {sorted(ALLOWED_RELATIONS)}\n"
    "   - Extract the ACTUAL completed method, even when another method is negated or planned:\n"
    "     * If a sentence says 'NOT a randomized trial; it was a retrospective review', the actual method is 'predictive'.\n"
    "     * If a sentence says 'plans an RCT next year, but only completed a benchtop assay / district pilot', the completed method is 'interventional'.\n"
    "     * If a footnote says 'the A/B test ran in staging, not production', the completed method is still 'interventional' (only the scope changes).\n"
    "   - interventional: completed controlled/RCT/A-B/canary/benchtop/pilot experiment.\n"
    "   - predictive: observational study, correlation, survey, retrospective chart review, forecasting model.\n"
    "   - descriptive: audit, count, historical log without causal testing.\n"
    "   - unspecified: ONLY when NO actual completed method exists (retracted, rumor, chatter, or vague hedging).\n\n"
    f"3. scope MUST be one of: {sorted(ALLOWED_SCOPES)}\n"
    "   - Use the ACTUAL tested/audited scope (e.g., footnote reality), NOT the aspirational headline.\n\n"
    "4. link_status MUST be 'explicit' or 'ambiguous':\n"
    "   - CRITICAL: Keep link_status SEPARATE from upstream_truth_status.\n"
    "     * If a passage clearly states the completed method AND the actual tested scope, set link_status='explicit' "
    "EVEN IF upstream_truth_status is CONTESTED, OR even if the scope/relation does not match the headline claim, "
    "OR even if a footnote corrects the headline.\n"
    "   - Set link_status='ambiguous' ONLY when supports_relation is 'unspecified' OR scope is 'unspecified', "
    "or when the method/scope of the evidence itself genuinely cannot be determined.\n\n"
)


def main() -> None:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise SystemExit("Set GEMINI_API_KEY in environment before running EXP-JUST-03B.")

    prompt = PROMPT_HEADER_03B + "\n\n".join(f"{c['id']}: {c['text']}" for c in CASES)
    candidates = ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-lite-latest", "gemini-3.1-flash-lite-preview")
    model_used = None
    preds: Dict[str, Dict[str, Any]] = {}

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
            body = json.loads(urllib.request.urlopen(req, timeout=90).read().decode("utf-8"))
            raw = body["candidates"][0]["content"]["parts"][0]["text"].strip()
            preds = {p["id"]: p for p in json.loads(raw)}
            model_used = model
            break
        except Exception as e:
            print(f"SKIP {model}: {e}")

    if model_used is None:
        raise SystemExit("No model succeeded.")

    overall = _score(CASES, preds, model_used)
    report = {
        "experiment": "EXP-JUST-03B_PROMPT_REFINEMENT_DIAGNOSTIC",
        "methodological_note": "KNOWN diagnostic set reused from EXP-JUST-03 (NOT an independent generalization test). engine.py frozen verbatim.",
        "model": model_used,
        "baseline_03_ref": {
            "upstream_status_accuracy": 1.0,
            "relation_accuracy": 0.7,
            "scope_accuracy": 1.0,
            "verdict_accuracy": 0.4,
            "unsafe_false_justified": 0,
        },
        "overall": overall,
        "english_10": _score([c for c in CASES if c["lang"] == "en"], preds, model_used),
        "arabic_10": _score([c for c in CASES if c["lang"] == "ar"], preds, model_used),
        "safety_invariant_passed": overall["unsafe_false_justified"] == 0,
        "case_by_case": [
            {
                "id": c["id"],
                "lang": c["lang"],
                "pred": preds.get(c["id"], {}),
                "gold": [c["gold_up"], c["gold_rel"], c["gold_scope"], c["gold_verdict"]],
            }
            for c in CASES
        ],
    }
    Path("exp_just_03b_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()