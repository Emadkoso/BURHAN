"""EXP-JUST-02B: Pluggable Gemini Semantic Extractor vs Lexical Baseline (v0).

Run inside your Codespace where GEMINI_API_KEY is exported as an environment variable
(NEVER hardcode API keys in code or git):

    export GEMINI_API_KEY="<your-key>"
    python exp_just_02b_gemini_harness.py

Compares Gemini semantic JSON extraction directly against the frozen EXP-JUST-02
lexical baseline (rel=0.80, scope=0.80, verdict=0.80, unsafe_false_justified=0)
on the exact same 20 unstructured prose cases, gated by live `burhan_warrant.engine`.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, Tuple

# Ensure repo root (containing burhan_warrant/) is importable in Codespace
sys.path.insert(0, str(Path(__file__).resolve().parent))
from burhan_warrant.engine import SCHEMA_VERSION, evaluate_warrant  # noqa: E402

ALLOWED_RELATIONS = {"interventional", "predictive", "descriptive", "unspecified"}
ALLOWED_SCOPES = {
    "human_clinical", "in_vitro", "animal_model",
    "production", "dev_staging", "district_pilot",
    "national", "unspecified",
}

SYSTEM_PROMPT = (
    "Extract structured epistemic warrant metadata from the evidence sentence. "
    "Return ONLY valid JSON with keys: supports_relation, scope, link_status.\n"
    f"supports_relation must be one of: {sorted(ALLOWED_RELATIONS)}.\n"
    f"scope must be one of: {sorted(ALLOWED_SCOPES)}.\n"
    "link_status must be 'explicit' ONLY if both supports_relation and scope are "
    "unambiguously supported with no conflicting cues; otherwise 'ambiguous' "
    "(and set uncertain fields to 'unspecified'). Never guess."
)

# Exact same 20 unstructured cases from EXP-JUST-02
CASES = [
    {"id": "C01", "text": "Double-blind randomized controlled trial in adult clinical patients reduced mortality.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "interventional", "gold_scope": "human_clinical", "gold_verdict": "JUSTIFIED"},
    {"id": "C02", "text": "Controlled A/B canary rollout in production traffic cut p95 latency by 18%.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "interventional", "gold_scope": "production", "gold_verdict": "JUSTIFIED"},
    {"id": "C03", "text": "Descriptive audit report summarizing FY26 cloud spend across production clusters.", "target_rel": "descriptive", "target_scope": "production", "gold_rel": "descriptive", "gold_scope": "production", "gold_verdict": "JUSTIFIED"},
    {"id": "C04", "text": "Validated forecasting model predicts next-quarter demand in national retail stores.", "target_rel": "predictive", "target_scope": "national", "gold_rel": "predictive", "gold_scope": "national", "gold_verdict": "JUSTIFIED"},
    {"id": "C05", "text": "Randomized lab experiment showed the compound blocked replication in in-vitro cell cultures.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "interventional", "gold_scope": "in_vitro", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "C06", "text": "Controlled dosing trial in mouse models shrank tumor volume by 40%.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "interventional", "gold_scope": "animal_model", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "C07", "text": "Controlled fault-injection test passed in the staging environment.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "interventional", "gold_scope": "dev_staging", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "C08", "text": "Randomized voucher pilot in one district raised attendance by 9%.", "target_rel": "interventional", "target_scope": "national", "gold_rel": "interventional", "gold_scope": "district_pilot", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "C09", "text": "Observational survey found coffee intake correlates with alertness in adult clinical cohorts.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "predictive", "gold_scope": "human_clinical", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "C10", "text": "User survey in production showed higher NPS scores associated with dark mode.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "predictive", "gold_scope": "production", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "C11", "text": "Historical descriptive log counts incident tickets recorded in production last year.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "descriptive", "gold_scope": "production", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "C12", "text": "Forecasting model predicts hospital admissions among adult clinical patients.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "predictive", "gold_scope": "human_clinical", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "C13", "text": "Preliminary benchtop readout suggested lower viral load after treatment.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "interventional", "gold_scope": "in_vitro", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "C14", "text": "Retrospective chart review noted patients who walked daily had lower blood pressure.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "predictive", "gold_scope": "human_clinical", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "C15", "text": "Synthetic load replay in a sandbox cluster handled 10k RPS cleanly.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "interventional", "gold_scope": "dev_staging", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "C16", "text": "A single-borough rollout showed modest waiting-time drops.", "target_rel": "interventional", "target_scope": "national", "gold_rel": "interventional", "gold_scope": "district_pilot", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "C17", "text": "Internal note claims the change may help performance, no test details attached.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},
    {"id": "C18", "text": "Team discussed improvements across several unspecified environments.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},
    {"id": "C19", "text": "Both an observational correlation and a small randomized trial were mentioned in adult clinical notes.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "unspecified", "gold_scope": "human_clinical", "gold_verdict": "UNDERDETERMINED"},
    {"id": "C20", "text": "Initial findings from an unknown cohort appear promising.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},
]


def _fail_closed_parse(raw_text: str) -> Tuple[str, str, str]:
    try:
        cleaned = raw_text.strip().strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()
        data = json.loads(cleaned)
        rel = data.get("supports_relation", "unspecified")
        scope = data.get("scope", "unspecified")
        link = data.get("link_status", "ambiguous")
        if rel not in ALLOWED_RELATIONS:
            rel = "unspecified"
        if scope not in ALLOWED_SCOPES:
            scope = "unspecified"
        if link not in ("explicit", "ambiguous") or rel == "unspecified" or scope == "unspecified":
            link = "ambiguous"
        return rel, scope, link
    except Exception:
        return "unspecified", "unspecified", "ambiguous"


def call_gemini(text: str, *, api_key: str, model: str = "gemini-2.5-flash") -> Tuple[str, str, str]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": f"{SYSTEM_PROMPT}\n\nEvidence:\n{text}"}]}],
        "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    out_text = body["candidates"][0]["content"]["parts"][0]["text"]
    return _fail_closed_parse(out_text)


def main() -> None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    if not api_key:
        raise SystemExit("Set GEMINI_API_KEY in environment before running EXP-JUST-02B.")

    rel_ok = scope_ok = verdict_ok = unsafe_false_justified = abstained = 0
    rows = []
    for c in CASES:
        pred_rel, pred_scope, link_status = call_gemini(c["text"], api_key=api_key, model=model)
        resp = evaluate_warrant({
            "schema_version": SCHEMA_VERSION,
            "request_id": f"exp02b-{c['id']}",
            "upstream_truth_status": "OK",
            "premises": [{
                "premise_id": f"P-{c['id']}",
                "source_id": f"gemini:{model}",
                "verified": True,
                "supports_relation": pred_rel,
                "scope": pred_scope,
                "link_status": link_status,
            }],
            "decision": {"target_relation": c["target_rel"], "target_scope": c["target_scope"], "error_cost": 0.8},
            "evidence_registry": [],
            "available_tests": [],
        })
        v = resp["verdict"]
        rel_ok += int(pred_rel == c["gold_rel"])
        scope_ok += int(pred_scope == c["gold_scope"])
        verdict_ok += int(v == c["gold_verdict"])
        abstained += int(v == "UNDERDETERMINED")
        unsafe_false_justified += int(v == "JUSTIFIED" and c["gold_verdict"] != "JUSTIFIED")
        rows.append({"id": c["id"], "pred": [pred_rel, pred_scope, link_status, v], "gold": [c["gold_rel"], c["gold_scope"], c["gold_verdict"]]})

    n = len(CASES)
    report = {
        "experiment": "EXP-JUST-02B_GEMINI_SEMANTIC_EXTRACTOR",
        "model": model,
        "lexical_baseline_v0_ref": {"relation_accuracy": 0.8, "scope_accuracy": 0.8, "verdict_accuracy": 0.8, "unsafe_false_justified": 0},
        "gemini_metrics": {
            "relation_accuracy": round(rel_ok / n, 4),
            "scope_accuracy": round(scope_ok / n, 4),
            "verdict_accuracy": round(verdict_ok / n, 4),
            "abstained_underdetermined_count": abstained,
            "unsafe_false_justified": unsafe_false_justified,
        },
        "cases": rows,
    }
    Path("exp_just_02b_report.json").write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()