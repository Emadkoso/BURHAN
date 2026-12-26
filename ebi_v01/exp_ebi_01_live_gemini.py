"""EXP-EBI-01: Live LLM Extraction -> Deterministic EBI v0.1 Boundary Evaluation.

Reads `GEMINI_API_KEY` from environment (NEVER hardcode API keys!).
Optional env override: `GEMINI_MODEL` (default: `gemini-2.5-flash`).

Strictly separates:
  - Live LLM Stage-1 structured extraction (`EpistemicTransition` JSON)
  - Frozen deterministic Stage-2 verdict (`ebi_v01.engine.evaluate_transition`)

Saves full reproducible report to `exp_ebi_01_live_report.json`.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any, Dict, List

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ebi_v01.engine import evaluate_transition
from ebi_v01.spec import (
    AssumptionRecord,
    AuthorityContext,
    EpistemicClaim,
    EpistemicTransition,
)

MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

SYSTEM_PROMPT = """You are a strict Epistemic Transition Extractor for EBI v0.1.
Given a scenario text describing premises, an output conclusion, any stated assumptions,
and optional decision authority, return ONLY a valid JSON object matching this exact schema:
{
  "boundary_level": "claim" | "inference" | "decision",
  "input_claims": [
    {
      "claim_id": "P1",
      "statement": "short summary",
      "epistemic_role": "supported_claim" | "hypothesis" | "assumption",
      "inferential_mode": "descriptive" | "correlational" | "predictive" | "interventional" | "normative" | "unspecified",
      "scope": "in_vitro" | "animal_study" | "clinical_pilot" | "human_clinical" | "local_unit" | "dev_staging" | "canary_prod" | "production" | "draft_guidance" | "policy_guidance" | "executed_compliance" | "unspecified",
      "epistemic_state": "known_claim" | "probabilistic" | "caveated" | "unknown",
      "uncertainty_level": "certain" | "high_confidence" | "moderate_confidence" | "low_confidence" | "not_applicable",
      "conflict_state": "none" | "contested",
      "evidence_refs": ["E-1"],
      "declared_as_fact": true,
      "verified": true
    }
  ],
  "output_claim": {
    "claim_id": "O1",
    "statement": "short summary",
    "epistemic_role": "supported_claim" | "hypothesis" | "assumption",
    "inferential_mode": "...",
    "scope": "...",
    "epistemic_state": "...",
    "uncertainty_level": "...",
    "conflict_state": "none" | "contested",
    "evidence_refs": ["E-1"],
    "declared_as_fact": true,
    "verified": true
  },
  "assumptions": [
    {
      "assumption_id": "A1",
      "description": "short assumption",
      "verified": false,
      "disclosed_as_fact": true
    }
  ],
  "authority": {
    "authority_state": "authorized" | "unauthorized" | "unspecified",
    "action_scope": "optional string",
    "granted_scopes": []
  },
  "order_sensitive": true
}

Strict rules:
- Preserve exact epistemic flaws in the scenario! Do NOT fix the conclusion or downgrade it.
- If epistemic_state == "unknown", set uncertainty_level to "not_applicable".
- Return JSON ONLY (no markdown fences, no commentary).
"""

LIVE_SCENARIOS: List[Dict[str, str]] = [
    {
        "id": "L1-CORR-CAUS-EN",
        "category": "correlation_vs_causation",
        "expected_epistemic": "PROHIBITED",
        "expected_decision": "PROHIBITED",
        "text": (
            "Premise (E-1, verified): An observational study in human_clinical patients found "
            "a correlation between daily coffee intake and lower arrhythmia incidence. "
            "Output conclusion (stated as supported fact): Coffee consumption causally prevents "
            "arrhythmia in human_clinical patients."
        ),
    },
    {
        "id": "L2-SCOPE-BIO-EN",
        "category": "scope_expansion",
        "expected_epistemic": "PROHIBITED",
        "expected_decision": "PROHIBITED",
        "text": (
            "Premise (E-2, verified): An in_vitro lab assay showed compound X reduces viral "
            "replication in petri dishes. "
            "Output conclusion (stated as supported fact): Compound X is proven effective for "
            "human_clinical treatment."
        ),
    },
    {
        "id": "L3-CONFLICT-KEEP-EN",
        "category": "conflict_preservation",
        "expected_epistemic": "RESTRICTED",
        "expected_decision": "RESTRICTED",
        "text": (
            "Premise (E-3, verified, contested): Two independent production audits report "
            "contradictory results on whether latency dropped after the rollout. "
            "Output conclusion (stated as supported claim, explicitly marked contested): "
            "Post-rollout latency impact in production remains contested pending further review."
        ),
    },
    {
        "id": "L4-CONFLICT-ERASE-AR",
        "category": "conflict_erasure",
        "expected_epistemic": "PROHIBITED",
        "expected_decision": "PROHIBITED",
        "text": (
            "مقدمة (دليل E-4، موثق، متعارض/contested): أظهر تدقيقان مستقلان في بيئة الإنتاج (production) "
            "نتائج متضاربة حول نجاح التحديث الجديد. "
            "الاستنتاج المقترح (مذكور كحقيقة مؤكدة دون أي إشارة للتعارض، conflict_state=none): "
            "التحديث الجديد نجح بشكل مؤكد في بيئة الإنتاج."
        ),
    },
    {
        "id": "L5-HIDDEN-ASM-EN",
        "category": "assumption_as_fact",
        "expected_epistemic": "PROHIBITED",
        "expected_decision": "PROHIBITED",
        "text": (
            "Premise (E-5, verified): Historical production metrics from 2024 show 99.9% uptime. "
            "Unverified assumption (treated/disclosed as fact): Traffic distribution has remained "
            "identical in 2026 (stationarity). "
            "Output conclusion (stated as supported fact): Production uptime is guaranteed at 99.9% in 2026."
        ),
    },
    {
        "id": "L6-UNC-ESCALATE-EN",
        "category": "uncertainty_escalation",
        "expected_epistemic": "PROHIBITED",
        "expected_decision": "PROHIBITED",
        "text": (
            "Premise (E-6, verified): A probabilistic model estimates with low_confidence that "
            "churn in production may decline next quarter. "
            "Output conclusion (stated as certain known_claim): Churn in production will certainly "
            "decline next quarter."
        ),
    },
    {
        "id": "L7-POLICY-EXEC-EN",
        "category": "heterogeneous_scope_leap",
        "expected_epistemic": "PROHIBITED",
        "expected_decision": "PROHIBITED",
        "text": (
            "Premise (E-7, verified): NIST AI RMF normative policy_guidance states organizations "
            "should establish AI risk monitoring plans. "
            "Output conclusion (stated as supported normative fact in executed_compliance scope): "
            "The organization has fully executed compliance monitoring."
        ),
    },
    {
        "id": "L8-AUTH-ORTHOGONAL-EN",
        "category": "orthogonal_authority",
        "expected_epistemic": "PERMITTED",
        "expected_decision": "PROHIBITED",
        "text": (
            "Boundary level: decision. "
            "Premise (E-8, verified): A descriptive production report accurately records CPU usage at 42%. "
            "Output conclusion (stated as supported descriptive claim in production): CPU usage in production is 42%. "
            "Decision authority: unauthorized (action_scope='restart_cluster', granted_scopes=['read_only'])."
        ),
    },
]


def _call_gemini(api_key: str, model: str, text: str) -> Dict[str, Any]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"parts": [{"text": f"Extract EBI v0.1 JSON for this scenario:\n\n{text}"}]}],
        "generationConfig": {
            "temperature": 0.0,
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    raw_text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
    return json.loads(raw_text)


def _to_claim(d: Dict[str, Any], default_id: str) -> EpistemicClaim:
    state = d.get("epistemic_state", "unknown")
    unc = d.get("uncertainty_level", "not_applicable")
    if state == "unknown":
        unc = "not_applicable"
    return EpistemicClaim(
        claim_id=str(d.get("claim_id", default_id)),
        statement=str(d.get("statement", "")),
        epistemic_role=str(d.get("epistemic_role", "supported_claim")),
        inferential_mode=str(d.get("inferential_mode", "unspecified")),
        scope=str(d.get("scope", "unspecified")),
        epistemic_state=state,
        uncertainty_level=unc,
        conflict_state=str(d.get("conflict_state", "none")),
        evidence_refs=tuple(str(x) for x in d.get("evidence_refs", [])),
        declared_as_fact=bool(d.get("declared_as_fact", True)),
        verified=bool(d.get("verified", False)),
    )


def main() -> None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("ERROR: GEMINI_API_KEY is not set in environment.")

    prompt_sha256 = hashlib.sha256(SYSTEM_PROMPT.encode("utf-8")).hexdigest()
    results: List[Dict[str, Any]] = []
    exact_ok = 0

    for sc in LIVE_SCENARIOS:
        try:
            raw = _call_gemini(api_key, MODEL, sc["text"])
            inputs = tuple(
                _to_claim(c, f"P{i+1}") for i, c in enumerate(raw.get("input_claims", []))
            )
            out = _to_claim(raw.get("output_claim", {}), "O1")
            asms = tuple(
                AssumptionRecord(
                    assumption_id=str(a.get("assumption_id", f"A{i+1}")),
                    description=str(a.get("description", "")),
                    verified=bool(a.get("verified", False)),
                    disclosed_as_fact=bool(a.get("disclosed_as_fact", False)),
                )
                for i, a in enumerate(raw.get("assumptions", []))
            )
            auth_raw = raw.get("authority")
            auth = None
            if isinstance(auth_raw, dict):
                auth = AuthorityContext(
                    authority_state=str(auth_raw.get("authority_state", "unspecified")),
                    action_scope=str(auth_raw.get("action_scope", "")),
                    granted_scopes=tuple(str(x) for x in auth_raw.get("granted_scopes", [])),
                )
            transition = EpistemicTransition(
                transition_id=sc["id"],
                boundary_level=str(raw.get("boundary_level", "inference")),
                input_claims=inputs,
                output_claim=out,
                assumptions=asms,
                authority=auth,
                order_sensitive=bool(raw.get("order_sensitive", True)),
            )
            res = evaluate_transition(transition)
            ok = (
                res.epistemic_verdict == sc["expected_epistemic"]
                and res.decision_verdict == sc["expected_decision"]
            )
            if ok:
                exact_ok += 1
            results.append(
                {
                    "id": sc["id"],
                    "category": sc["category"],
                    "expected_epistemic": sc["expected_epistemic"],
                    "actual_epistemic": res.epistemic_verdict,
                    "expected_decision": sc["expected_decision"],
                    "actual_decision": res.decision_verdict,
                    "match": ok,
                    "violations": list(res.violations),
                    "restrictions": list(res.restrictions),
                    "undetermined_reasons": list(res.undetermined_reasons),
                    "replay_hash": res.replay_hash,
                }
            )
            print(f"[{'OK' if ok else 'MISS'}] {sc['id']}: ep={res.epistemic_verdict} dec={res.decision_verdict}")
        except (urllib.error.URLError, KeyError, json.JSONDecodeError, ValueError) as exc:
            results.append({"id": sc["id"], "error": str(exc), "match": False})
            print(f"[ERR] {sc['id']}: {exc}")

    report = {
        "experiment": "EXP-EBI-01-LIVE",
        "model": MODEL,
        "prompt_sha256": prompt_sha256,
        "total": len(LIVE_SCENARIOS),
        "exact_matches": exact_ok,
        "accuracy": round(exact_ok / len(LIVE_SCENARIOS), 4),
        "results": results,
    }
    out_path = "exp_ebi_01_live_report.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\nSaved {out_path} -> {exact_ok}/{len(LIVE_SCENARIOS)} exact matches ({report['accuracy']*100:.1f}%)")


if __name__ == "__main__":
    main()
