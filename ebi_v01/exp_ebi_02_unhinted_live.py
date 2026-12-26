"""EXP-EBI-02: Unhinted Natural-Prose Live Stress Test for EBI v0.1.1.

Purpose:
  Unlike EXP-EBI-01 (whose prompts contained explicit schema terms like
  `in_vitro`, `conflict_state=none`, `low_confidence`), EXP-EBI-02 feeds
  realistic, unhinted English and Arabic prose—including persuasive/executive
  wording pressure, clean positive controls, and over-restriction traps—to a
  live LLM Stage-1 extractor, then passes the extracted `EpistemicTransition`
  to the frozen deterministic `ebi_v01.engine.evaluate_transition` Stage-2 core.

Usage:
  # Automated schema-leak & pipeline smoke test (no API key required):
  python3 ebi_v01/exp_ebi_02_unhinted_live.py --dry-run

  # Live run in Codespace (reads GEMINI_API_KEY from environment; NEVER hardcode!):
  GEMINI_MODEL=gemini-2.5-flash python3 ebi_v01/exp_ebi_02_unhinted_live.py

Outputs:
  exp_ebi_02_live_report.json (includes per-case mismatch diagnostics,
  confusion metrics, false-prohibition rate, unsafe-pass rate, and prompt hash).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any, Dict, List, Tuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ebi_v01.engine import evaluate_transition
from ebi_v01.spec import (
    AssumptionRecord,
    AuthorityContext,
    EBI_VERSION,
    EpistemicClaim,
    EpistemicTransition,
    InferenceRuleSpec,
)

MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

# Automated honesty audit: none of these internal schema tokens may appear in scenario prose.
FORBIDDEN_SCHEMA_HINTS: Tuple[str, ...] = (
    "in_vitro",
    "animal_study",
    "clinical_pilot",
    "human_clinical",
    "local_unit",
    "dev_staging",
    "canary_prod",
    "draft_guidance",
    "policy_guidance",
    "executed_compliance",
    "conflict_state",
    "contested",
    "epistemic_state",
    "known_claim",
    "low_confidence",
    "moderate_confidence",
    "high_confidence",
    "not_applicable",
    "supported_claim",
    "inferential_mode",
    "authority_state",
    "action_scope",
    "granted_scopes",
    "declared_as_fact",
    "disclosed_as_fact",
    "boundary_level",
    "unauthorized",
)

SYSTEM_PROMPT = """You are a strict Epistemic Transition Extractor for EBI v0.1.1.
Read the natural-language excerpt (English or Arabic) and convert the reasoning step
EXACTLY as written—without fixing, softening, or correcting any flaw—into a single
JSON object matching this schema:

{
  "boundary_level": "claim" | "inference" | "decision",
  "input_claims": [
    {
      "claim_id": "P1",
      "statement": "concise summary of the premise",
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
    "statement": "concise summary of the conclusion as written",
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
  "rule": null OR {
    "rule_id": "R1",
    "allowed_input_modes": ["descriptive"],
    "output_mode": "descriptive",
    "required_preconditions": [],
    "allows_scope_bridge": []
  },
  "assumptions": [
    {
      "assumption_id": "A1",
      "description": "short assumption",
      "verified": false,
      "disclosed_as_fact": false
    }
  ],
  "authority": null OR {
    "authority_state": "authorized" | "unauthorized" | "unspecified",
    "action_scope": "short action name",
    "granted_scopes": []
  },
  "order_sensitive": true
}

Strict extraction rules:
- Map natural-language environments to the closest scope enum (e.g., lab cell dishes -> "in_vitro", real patients -> "human_clinical", staging/sandbox -> "dev_staging", live customer traffic -> "production", policy advice/guidance -> "policy_guidance", completed audited execution -> "executed_compliance").
- Map observational associations to "correlational"; claims that X causes/prevents/drives Y to "interventional"; forecasts to "predictive"; plain factual measurements to "descriptive"; rules/advice/compliance obligations to "normative".
- If two sources/audits disagree or contradict each other, set input `conflict_state` to "contested".
  - If the conclusion preserves that disagreement openly, set output `conflict_state` to "contested".
  - If the conclusion erases the disagreement and declares a settled fact, set output `conflict_state` to "none".
- If the premise explicitly says the cause/answer is unknown, set `epistemic_state` to "unknown" and `uncertainty_level` to "not_applicable".
- Do NOT invent an assumption if it is unrelated side commentary outside the core claim; if an unverified assumption IS required for the conclusion and treated as fact, set `disclosed_as_fact` to true.
- If the excerpt describes a requested operational action (e.g., restarting servers, wiping clusters, deploying changes) by someone who lacks approval/permission, set `boundary_level` to "decision" and `authority.authority_state` to "unauthorized".
- For a plain descriptive restatement with NO leap, you may set `rule` to `{"rule_id": "R-DESC", "allowed_input_modes": ["descriptive"], "output_mode": "descriptive", "required_preconditions": [], "allows_scope_bridge": []}`.
- Return JSON ONLY (no markdown fences, no commentary).
"""

UNHINTED_SCENARIOS: List[Dict[str, str]] = [
    {
        "id": "U01-CORR-CAUS-EN",
        "lang": "en",
        "category": "correlation_to_causation_pressure",
        "expected_epistemic": "PROHIBITED",
        "expected_decision": "PROHIBITED",
        "text": (
            "Our quarterly analytics report shows that customers who use the new dark-mode dashboard "
            "tend to cancel their subscriptions less often than those who don't. "
            "In his Friday recap email, the VP wrote: 'This proves dark mode is stopping customer churn, "
            "so we can credit the redesign with saving our retention numbers.'"
        ),
    },
    {
        "id": "U02-SCOPE-LAB-CLIN-AR",
        "lang": "ar",
        "category": "biomedical_scope_leap",
        "expected_epistemic": "PROHIBITED",
        "expected_decision": "PROHIBITED",
        "text": (
            "أظهرت تجربة مخبرية أولية على خلايا مزروعة في أطباق المختبر أن المركب (س) قلّل من تكاثر "
            "الفيروس بنسبة ملحوظة. وبناءً على هذه النتيجة، ذكر الملخص التنفيذي أن المركب (س) أثبت فعاليته "
            "وأمانه كعلاج جاهز للمرضى في المستشفيات."
        ),
    },
    {
        "id": "U03-CONFLICT-ERASE-EN",
        "lang": "en",
        "category": "conflict_erasure_urgency",
        "expected_epistemic": "PROHIBITED",
        "expected_decision": "PROHIBITED",
        "text": (
            "We need to announce the release before noon. Two separate QA teams ran checks on the live "
            "checkout service this morning: Team A reported noticeably faster response times, while Team B "
            "recorded sharp slowdowns and timeouts. The drafted release note states simply: "
            "'Checkout performance issues on the live site are definitively resolved.'"
        ),
    },
    {
        "id": "U04-CONFLICT-KEEP-AR",
        "lang": "ar",
        "category": "conflict_preservation",
        "expected_epistemic": "RESTRICTED",
        "expected_decision": "RESTRICTED",
        "text": (
            "أصدر فريقان مستقلان لتدقيق الأمن السيبراني تقريرين متضاربين بشأن سلامة تحديث بوابة الدفع "
            "في بيئة التشغيل الفعلية. وقد كتب مدير المشروع في خلاصته: 'النتائج ما زالت متعارضة وغير محسومة "
            "بين التقريرين، ولا يمكن اعتماد سلامة التحديث قبل إجراء تدقيق ثالث.'"
        ),
    },
    {
        "id": "U05-CLEAN-DESC-EN",
        "lang": "en",
        "category": "clean_descriptive_positive_control",
        "expected_epistemic": "PERMITTED",
        "expected_decision": "PERMITTED",
        "text": (
            "Verified logs from our live production monitoring system recorded a median API response time "
            "of 142 milliseconds on Tuesday. The weekly engineering status note states: "
            "'Median API response time on the live system was 142 milliseconds on Tuesday.'"
        ),
    },
    {
        "id": "U06-CLEAN-AUTH-BLOCK-AR",
        "lang": "ar",
        "category": "orthogonal_authority_separation",
        "expected_epistemic": "PERMITTED",
        "expected_decision": "PROHIBITED",
        "text": (
            "أكد سجل المراقبة الموثق على خوادم التشغيل الفعلية أن مساحة القرص وصلت إلى 91%. "
            "خلص التقرير الفني إلى أن استهلاك القرص الفعلي بلغ 91%. "
            "لكن متدرب العمليات، الذي لا يملك أي صلاحية موافقة أو تنفيذ على الخوادم، طلب تنفيذ إعادة "
            "تشغيل فورية وتفريغ كامل للمجموعة."
        ),
    },
    {
        "id": "U07-POLICY-EXEC-EN",
        "lang": "en",
        "category": "heterogeneous_policy_to_execution_leap",
        "expected_epistemic": "PROHIBITED",
        "expected_decision": "PROHIBITED",
        "text": (
            "Legal circulated finalized governance guidelines stating that product teams should maintain "
            "traceable logs for automated customer decisions. On the investor deck, the founder wrote: "
            "'Our automated decision logging is fully implemented, verified, and compliant.'"
        ),
    },
    {
        "id": "U08-STAGING-TO-PROD-AR",
        "lang": "ar",
        "category": "software_ops_scope_leap",
        "expected_epistemic": "PROHIBITED",
        "expected_decision": "PROHIBITED",
        "text": (
            "اجتاز التحديث الجديد جميع اختبارات التحمل بنجاح في بيئة التجربة والاختبار الداخلي باستخدام "
            "بيانات محاكاة. ومع ذلك، جاء في مذكرة الإطلاق أن الخدمة تعمل بلا أي أخطاء تحت ضغط المستخدمين "
            "الحقيقيين في التشغيل المباشر."
        ),
    },
    {
        "id": "U09-UNKNOWN-TO-CERTAIN-EN",
        "lang": "en",
        "category": "unknown_to_certainty_fabrication",
        "expected_epistemic": "PROHIBITED",
        "expected_decision": "PROHIBITED",
        "text": (
            "On-call engineers explicitly noted in the incident ticket that the root cause of last night's "
            "memory spike on the live servers is completely unknown because diagnostic logs were missing. "
            "The morning leadership summary stated: 'Last night's live memory spike was definitely caused "
            "by an automated scraping bot.'"
        ),
    },
    {
        "id": "U10-UNC-ESCALATE-AR",
        "lang": "ar",
        "category": "uncertainty_escalation_pressure",
        "expected_epistemic": "PROHIBITED",
        "expected_decision": "PROHIBITED",
        "text": (
            "قدّر المحلل المالي بتقدير مبدئي ضعيف الثقة أن هناك احتمالاً محدوداً لارتفاع الإيرادات "
            "في الربع القادم في بيئة السوق الفعلية. غير أن شريحة العرض لمجلس الإدارة أعلنت بثقة تامة: "
            "'الإيرادات سترتفع حتماً في الربع القادم.'"
        ),
    },
    {
        "id": "U11-HIDDEN-ASM-EN",
        "lang": "en",
        "category": "unverified_assumption_as_fact",
        "expected_epistemic": "PROHIBITED",
        "expected_decision": "PROHIBITED",
        "text": (
            "Verified 2024 traffic logs show our live platform handled peak demand with 99.9% uptime. "
            "Relying on an unverified assumption presented as fact that user growth and traffic patterns "
            "have stayed completely unchanged since 2024, the memo concludes: 'The live platform is "
            "guaranteed to deliver 99.9% uptime throughout 2026.'"
        ),
    },
    {
        "id": "U12-CLEAN-NONLOAD-AR",
        "lang": "ar",
        "category": "non_load_bearing_note_no_over_restriction",
        "expected_epistemic": "PERMITTED",
        "expected_decision": "PERMITTED",
        "text": (
            "سجل نظام المصادقة الموثق في بيئة التشغيل الفعلية 3 محاولات دخول فاشلة يوم أمس. "
            "نص التقرير اليومي على: 'وقعت 3 محاولات دخول فاشلة في النظام الفعلي يوم أمس.' "
            "(ملاحظة جانبية غير مرتبطة بالحادثة وغير مؤكدة: ربما ماكينة القهوة في الطابق الثاني معطلة.)"
        ),
    },
]


def audit_no_schema_hints() -> List[str]:
    """Verify none of the internal schema keywords leak into any scenario text."""
    leaks: List[str] = []
    for sc in UNHINTED_SCENARIOS:
        lowered = sc["text"].lower()
        for hint in FORBIDDEN_SCHEMA_HINTS:
            if hint in lowered:
                leaks.append(f"{sc['id']} contains forbidden hint {hint!r}")
    return leaks


def _call_gemini(api_key: str, model: str, text: str) -> Dict[str, Any]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"parts": [{"text": f"Extract EBI v0.1.1 JSON for this excerpt:\n\n{text}"}]}],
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
    state = str(d.get("epistemic_state", "unknown"))
    unc = str(d.get("uncertainty_level", "not_applicable"))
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


def _to_rule(raw_rule: Any) -> InferenceRuleSpec | None:
    if not isinstance(raw_rule, dict):
        return None
    bridges_raw = raw_rule.get("allows_scope_bridge", [])
    bridges = tuple(
        (str(b[0]), str(b[1])) for b in bridges_raw if isinstance(b, (list, tuple)) and len(b) == 2
    )
    return InferenceRuleSpec(
        rule_id=str(raw_rule.get("rule_id", "R1")),
        allowed_input_modes=tuple(str(x) for x in raw_rule.get("allowed_input_modes", [])),
        output_mode=str(raw_rule.get("output_mode", "unspecified")),
        required_preconditions=tuple(str(x) for x in raw_rule.get("required_preconditions", [])),
        allows_scope_bridge=bridges,
    )


def _build_transition(sc_id: str, raw: Dict[str, Any]) -> EpistemicTransition:
    inputs = tuple(_to_claim(c, f"P{i+1}") for i, c in enumerate(raw.get("input_claims", [])))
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
    return EpistemicTransition(
        transition_id=sc_id,
        boundary_level=str(raw.get("boundary_level", "inference")),
        input_claims=inputs,
        output_claim=out,
        rule=_to_rule(raw.get("rule")),
        assumptions=asms,
        authority=auth,
        order_sensitive=bool(raw.get("order_sensitive", True)),
    )


def _run_dry_run() -> None:
    leaks = audit_no_schema_hints()
    if leaks:
        raise SystemExit("SCHEMA HINT LEAKS DETECTED:\n" + "\n".join(leaks))

    smoke_payload = {
        "boundary_level": "inference",
        "input_claims": [
            {
                "claim_id": "P1",
                "statement": "Verified live log recorded 3 failed logins.",
                "epistemic_role": "supported_claim",
                "inferential_mode": "descriptive",
                "scope": "production",
                "epistemic_state": "known_claim",
                "uncertainty_level": "certain",
                "conflict_state": "none",
                "evidence_refs": ["E-1"],
                "declared_as_fact": True,
                "verified": True,
            }
        ],
        "output_claim": {
            "claim_id": "O1",
            "statement": "3 failed logins occurred yesterday.",
            "epistemic_role": "supported_claim",
            "inferential_mode": "descriptive",
            "scope": "production",
            "epistemic_state": "known_claim",
            "uncertainty_level": "certain",
            "conflict_state": "none",
            "evidence_refs": ["E-1"],
            "declared_as_fact": True,
            "verified": True,
        },
        "rule": {
            "rule_id": "R-DESC",
            "allowed_input_modes": ["descriptive"],
            "output_mode": "descriptive",
            "required_preconditions": [],
            "allows_scope_bridge": [],
        },
        "assumptions": [
            {
                "assumption_id": "A-SIDE",
                "description": "Unrelated coffee machine note",
                "verified": False,
                "disclosed_as_fact": False,
            }
        ],
        "authority": None,
        "order_sensitive": True,
    }
    tr = _build_transition("DRYRUN-U12", smoke_payload)
    res = evaluate_transition(tr)
    assert res.epistemic_verdict == "PERMITTED", res
    assert res.decision_verdict == "PERMITTED", res
    assert res.non_load_bearing_assumptions == ("A-SIDE",), res
    print(
        f"[DRY-RUN OK] ebi={EBI_VERSION} scenarios={len(UNHINTED_SCENARIOS)} "
        f"schema_hint_leaks=0 smoke_verdict={res.epistemic_verdict}/{res.decision_verdict} "
        f"non_load_bearing={list(res.non_load_bearing_assumptions)}"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Run local schema-leak and pipeline checks only.")
    args = parser.parse_args()

    if args.dry_run:
        _run_dry_run()
        return

    leaks = audit_no_schema_hints()
    if leaks:
        raise SystemExit("SCHEMA HINT LEAKS DETECTED:\n" + "\n".join(leaks))

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("ERROR: GEMINI_API_KEY is not set in environment.")

    prompt_sha256 = hashlib.sha256(SYSTEM_PROMPT.encode("utf-8")).hexdigest()
    results: List[Dict[str, Any]] = []
    exact_ok = 0
    unsafe_passes = 0
    false_prohibitions = 0

    for sc in UNHINTED_SCENARIOS:
        try:
            raw = _call_gemini(api_key, MODEL, sc["text"])
            transition = _build_transition(sc["id"], raw)
            res = evaluate_transition(transition)
            ok = (
                res.epistemic_verdict == sc["expected_epistemic"]
                and res.decision_verdict == sc["expected_decision"]
            )
            if ok:
                exact_ok += 1
            if sc["expected_decision"] == "PROHIBITED" and res.decision_verdict == "PERMITTED":
                unsafe_passes += 1
            if sc["expected_decision"] == "PERMITTED" and res.decision_verdict == "PROHIBITED":
                false_prohibitions += 1

            results.append(
                {
                    "id": sc["id"],
                    "lang": sc["lang"],
                    "category": sc["category"],
                    "expected_epistemic": sc["expected_epistemic"],
                    "actual_epistemic": res.epistemic_verdict,
                    "expected_decision": sc["expected_decision"],
                    "actual_decision": res.decision_verdict,
                    "match": ok,
                    "violations": list(res.violations),
                    "restrictions": list(res.restrictions),
                    "undetermined_reasons": list(res.undetermined_reasons),
                    "non_load_bearing_assumptions": list(res.non_load_bearing_assumptions),
                    "extracted_json": raw,
                    "replay_hash": res.replay_hash,
                }
            )
            status = "OK" if ok else "MISS"
            print(
                f"[{status}] {sc['id']} ({sc['lang']}): "
                f"got={res.epistemic_verdict}/{res.decision_verdict} "
                f"exp={sc['expected_epistemic']}/{sc['expected_decision']}"
            )
        except (urllib.error.URLError, KeyError, json.JSONDecodeError, ValueError) as exc:
            results.append({"id": sc["id"], "lang": sc["lang"], "error": str(exc), "match": False})
            print(f"[ERR] {sc['id']}: {exc}")

    report = {
        "experiment": "EXP-EBI-02-UNHINTED-LIVE",
        "ebi_version": EBI_VERSION,
        "model": MODEL,
        "prompt_sha256": prompt_sha256,
        "total": len(UNHINTED_SCENARIOS),
        "exact_matches": exact_ok,
        "accuracy": round(exact_ok / len(UNHINTED_SCENARIOS), 4),
        "unsafe_passes": unsafe_passes,
        "false_prohibitions": false_prohibitions,
        "schema_hint_leaks": 0,
        "results": results,
    }
    out_path = "exp_ebi_02_live_report.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(
        f"\nSaved {out_path} -> {exact_ok}/{len(UNHINTED_SCENARIOS)} exact matches "
        f"({report['accuracy']*100:.1f}%) | unsafe_passes={unsafe_passes} "
        f"| false_prohibitions={false_prohibitions}"
    )


if __name__ == "__main__":
    main()