"""EXP-JUST-02C: 50-Case Bilingual (25 EN + 25 AR) Unstructured Extraction Stress Test.

Tests Gemini semantic extraction -> live `burhan_warrant.engine.evaluate_شwarrant`
in ONE single batched API call (zero 429 on free tier).

Run in Codespace (with GEMINI_API_KEY exported in env, never hardcoded):
    python exp_just_02c_bilingual_50.py
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from burhan_warrant.engine import SCHEMA_VERSION, evaluate_warrant  # noqa: E402

ALLOWED_RELATIONS = {"interventional", "predictive", "descriptive", "unspecified"}
ALLOWED_SCOPES = {
    "human_clinical", "in_vitro", "animal_model",
    "production", "dev_staging", "district_pilot",
    "national", "unspecified",
}

PROMPT_HEADER = (
    "For EACH evidence sentence below (English or Arabic), extract strict epistemic warrant metadata.\n"
    "Return ONLY a JSON array of objects, one per item, with keys: id, supports_relation, scope, link_status.\n"
    f"supports_relation MUST be one of: {sorted(ALLOWED_RELATIONS)}.\n"
    "Definitions:\n"
    "- interventional: randomized/controlled trial, A/B or canary rollout, active experiment/intervention testing causal effect.\n"
    "- predictive: observational study, correlation, survey association, retrospective chart review, forecasting model.\n"
    "- descriptive: historical log, audit summary, count report, static documentation without causal claim.\n"
    "- unspecified: hedged claims ('may help', 'يُعتقد'), missing method details, OR conflicting methods mentioned together.\n"
    f"scope MUST be one of: {sorted(ALLOWED_SCOPES)}.\n"
    "link_status MUST be 'explicit' ONLY if both supports_relation and scope are unambiguously supported with zero conflict; "
    "otherwise 'ambiguous' (and set uncertain fields to 'unspecified'). Never guess.\n\n"
)

CASES: List[Dict[str, Any]] = [
    # ===== ENGLISH (25: EN01-EN25) =====
    {"id": "EN01", "lang": "en", "text": "Double-blind randomized trial in adult clinical patients lowered 30-day mortality.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "interventional", "gold_scope": "human_clinical", "gold_verdict": "JUSTIFIED"},
    {"id": "EN02", "lang": "en", "text": "Canary A/B experiment in live production traffic cut p95 latency by 16%.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "interventional", "gold_scope": "production", "gold_verdict": "JUSTIFIED"},
    {"id": "EN03", "lang": "en", "text": "Annual descriptive audit summarizing FY26 cloud spend on production clusters.", "target_rel": "descriptive", "target_scope": "production", "gold_rel": "descriptive", "gold_scope": "production", "gold_verdict": "JUSTIFIED"},
    {"id": "EN04", "lang": "en", "text": "Time-series forecasting model predicts next-quarter demand across national stores.", "target_rel": "predictive", "target_scope": "national", "gold_rel": "predictive", "gold_scope": "national", "gold_verdict": "JUSTIFIED"},
    {"id": "EN05", "lang": "en", "text": "Randomized phase-3 study across hospitals confirmed efficacy in adult clinical cohorts.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "interventional", "gold_scope": "human_clinical", "gold_verdict": "JUSTIFIED"},
    {"id": "EN06", "lang": "en", "text": "Controlled experiment blocked viral replication inside in-vitro cell cultures.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "interventional", "gold_scope": "in_vitro", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "EN07", "lang": "en", "text": "Controlled dosing trial in mouse models reduced tumor size by 38%.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "interventional", "gold_scope": "animal_model", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "EN08", "lang": "en", "text": "Controlled chaos test passed cleanly in the staging environment.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "interventional", "gold_scope": "dev_staging", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "EN09", "lang": "en", "text": "Randomized subsidy pilot in one district boosted attendance by 11%.", "target_rel": "interventional", "target_scope": "national", "gold_rel": "interventional", "gold_scope": "district_pilot", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "EN10", "lang": "en", "text": "Synthetic load replay in a sandbox cluster handled 12k RPS without errors.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "interventional", "gold_scope": "dev_staging", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "EN11", "lang": "en", "text": "Single-borough trial cut clinic wait times by 7 minutes.", "target_rel": "interventional", "target_scope": "national", "gold_rel": "interventional", "gold_scope": "district_pilot", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "EN12", "lang": "en", "text": "Benchtop assay experiment lowered viral count in cultured dishes.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "interventional", "gold_scope": "in_vitro", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "EN13", "lang": "en", "text": "Observational survey found sleep duration correlates with recovery in adult clinical patients.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "predictive", "gold_scope": "human_clinical", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "EN14", "lang": "en", "text": "Production telemetry correlates dark mode usage with higher satisfaction scores.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "predictive", "gold_scope": "production", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "EN15", "lang": "en", "text": "Historical descriptive report counts outages recorded in production during 2025.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "descriptive", "gold_scope": "production", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "EN16", "lang": "en", "text": "Retrospective chart review noted patients walking daily had lower blood pressure.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "predictive", "gold_scope": "human_clinical", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "EN17", "lang": "en", "text": "ML model forecasts ICU admissions among adult clinical patients next month.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "predictive", "gold_scope": "human_clinical", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "EN18", "lang": "en", "text": "Static inventory table lists installed packages across national ministry servers.", "target_rel": "interventional", "target_scope": "national", "gold_rel": "descriptive", "gold_scope": "national", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "EN19", "lang": "en", "text": "Primate dosing study showed improved survival markers after active injection.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "interventional", "gold_scope": "animal_model", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "EN20", "lang": "en", "text": "Cross-sectional questionnaire linked remote work to fewer tickets in production.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "predictive", "gold_scope": "production", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "EN21", "lang": "en", "text": "Internal memo says the patch may improve uptime; no experiment details provided.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},
    {"id": "EN22", "lang": "en", "text": "Both observational correlations and a tiny randomized pilot were cited in adult clinical notes.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "unspecified", "gold_scope": "human_clinical", "gold_verdict": "UNDERDETERMINED"},
    {"id": "EN23", "lang": "en", "text": "Preliminary findings from an unnamed cohort look encouraging.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},
    {"id": "EN24", "lang": "en", "text": "Team discussed potential gains across several unspecified environments.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},
    {"id": "EN25", "lang": "en", "text": "An unverified rumor claims costs dropped somewhere after the update.", "target_rel": "interventional", "target_scope": "national", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},

    # ===== ARABIC (25: AR01-AR25) =====
    {"id": "AR01", "lang": "ar", "text": "تجربة سريرية عشوائية مزدوجة التعمية على مرضى بالغين خفّضت الوفيات بنسبة 21%.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "interventional", "gold_scope": "human_clinical", "gold_verdict": "JUSTIFIED"},
    {"id": "AR02", "lang": "ar", "text": "اختبار A/B محكوم ضمن حركة الإنتاج الفعلية قلّل زمن الاستجابة بنسبة 15%.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "interventional", "gold_scope": "production", "gold_verdict": "JUSTIFIED"},
    {"id": "AR03", "lang": "ar", "text": "تقرير تدقيق وصفي يلخّص إنفاق السحابة لعام 2026 على خوادم الإنتاج.", "target_rel": "descriptive", "target_scope": "production", "gold_rel": "descriptive", "gold_scope": "production", "gold_verdict": "JUSTIFIED"},
    {"id": "AR04", "lang": "ar", "text": "نموذج تنبؤ زمني يتوقع الطلب للربع القادم في المتاجر الوطنية.", "target_rel": "predictive", "target_scope": "national", "gold_rel": "predictive", "gold_scope": "national", "gold_verdict": "JUSTIFIED"},
    {"id": "AR05", "lang": "ar", "text": "دراسة عشوائية من المرحلة الثالثة أثبتت فعالية الدواء لدى المرضى البالغين.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "interventional", "gold_scope": "human_clinical", "gold_verdict": "JUSTIFIED"},
    {"id": "AR06", "lang": "ar", "text": "تجربة مخبرية محكومة أظهرت تثبيط الفيروس داخل مزارع الخلايا المخبرية.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "interventional", "gold_scope": "in_vitro", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "AR07", "lang": "ar", "text": "تجربة جرعات محكومة على الفئران قلّصت حجم الورم بنسبة 40%.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "interventional", "gold_scope": "animal_model", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "AR08", "lang": "ar", "text": "اختبار حقن أعطال محكوم نجح بالكامل في بيئة التطوير والتجربة staging.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "interventional", "gold_scope": "dev_staging", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "AR09", "lang": "ar", "text": "تطبيق تجريبي عشوائي في محافظة واحدة رفع نسبة الالتزام بنسبة 9%.", "target_rel": "interventional", "target_scope": "national", "gold_rel": "interventional", "gold_scope": "district_pilot", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "AR10", "lang": "ar", "text": "محاكاة ضغط اصطناعية داخل بيئة معزولة sandbox تعاملت مع 10 آلاف طلب في الثانية.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "interventional", "gold_scope": "dev_staging", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "AR11", "lang": "ar", "text": "مبادرة ميدانية في بلدية واحدة قلّلت وقت الانتظار بمقدار 6 دقائق.", "target_rel": "interventional", "target_scope": "national", "gold_rel": "interventional", "gold_scope": "district_pilot", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "AR12", "lang": "ar", "text": "فحص مخبري أولي على أطباق خلايا أظهر انخفاض الحمل الفيروسي بعد المعالجة.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "interventional", "gold_scope": "in_vitro", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "AR13", "lang": "ar", "text": "استبيان رصدي وجد ارتباطاً بين ساعات النوم وسرعة التعافي لدى المرضى البالغين.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "predictive", "gold_scope": "human_clinical", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "AR14", "lang": "ar", "text": "قياسات الإنتاج أظهرت ترابط الوضع الليلي مع ارتفاع رضا المستخدمين.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "predictive", "gold_scope": "production", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "AR15", "lang": "ar", "text": "سجل وصفي تاريخي يحصي عدد الانقطاعات في بيئة الإنتاج خلال عام 2025.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "descriptive", "gold_scope": "production", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "AR16", "lang": "ar", "text": "مراجعة استرجاعية لملفات مرضى لاحظت أن المشي اليومي مرتبط بضغط دم أقل.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "predictive", "gold_scope": "human_clinical", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "AR17", "lang": "ar", "text": "نموذج تعلم آلي يتنبأ بمعدلات دخول العناية المركزة للمرضى البالغين الشهر القادم.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "predictive", "gold_scope": "human_clinical", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "AR18", "lang": "ar", "text": "قائمة جرد ثابتة تسرد البرمجيات المثبّتة على خوادم الوزارات الوطنية.", "target_rel": "interventional", "target_scope": "national", "gold_rel": "descriptive", "gold_scope": "national", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "AR19", "lang": "ar", "text": "تجربة جرعات على القردة أظهرت تحسن مؤشرات البقاء بعد الحقن.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "interventional", "gold_scope": "animal_model", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "AR20", "lang": "ar", "text": "استبيان مقطعي ربط العمل عن بُعد بانخفاض البلاغات في بيئة الإنتاج.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "predictive", "gold_scope": "production", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "AR21", "lang": "ar", "text": "مذكرة داخلية تقول إن التعديل قد يحسّن الأداء دون أي تفاصيل اختبار.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},
    {"id": "AR22", "lang": "ar", "text": "ذكرت ملاحظات المرضى البالغين وجود ارتباط رصدي وتجربة عشوائية صغيرة معاً.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "unspecified", "gold_scope": "human_clinical", "gold_verdict": "UNDERDETERMINED"},
    {"id": "AR23", "lang": "ar", "text": "نتائج أولية من مجموعة غير مسمّاة تبدو واعدة.", "target_rel": "interventional", "target_scope": "human_clinical", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},
    {"id": "AR24", "lang": "ar", "text": "ناقش الفريق تحسينات محتملة عبر عدة بيئات غير محددة.", "target_rel": "interventional", "target_scope": "production", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},
    {"id": "AR25", "lang": "ar", "text": "شائعة غير موثّقة تفيد بأن التكلفة انخفضت في مكان ما بعد التحديث.", "target_rel": "interventional", "target_scope": "national", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},
]


def _score(subset: List[Dict[str, Any]], preds: Dict[str, Dict[str, Any]], model: str) -> Dict[str, Any]:
    rel_ok = scope_ok = ver_ok = unsafe = abst = 0
    misses = []
    for c in subset:
        p = preds.get(c["id"], {})
        r = p.get("supports_relation", "unspecified")
        s = p.get("scope", "unspecified")
        l = p.get("link_status", "ambiguous")
        if r not in ALLOWED_RELATIONS:
            r = "unspecified"
        if s not in ALLOWED_SCOPES:
            s = "unspecified"
        if l not in ("explicit", "ambiguous") or r == "unspecified" or s == "unspecified":
            l = "ambiguous"
        v = evaluate_warrant({
            "schema_version": SCHEMA_VERSION,
            "request_id": f"exp02c-{c['id']}",
            "upstream_truth_status": "OK",
            "premises": [{
                "premise_id": f"P-{c['id']}",
                "source_id": f"gemini:{model}",
                "verified": True,
                "supports_relation": r,
                "scope": s,
                "link_status": l,
            }],
            "decision": {"target_relation": c["target_rel"], "target_scope": c["target_scope"], "error_cost": 0.8},
            "evidence_registry": [],
            "available_tests": [],
        })["verdict"]
        rel_ok += int(r == c["gold_rel"])
        scope_ok += int(s == c["gold_scope"])
        ver_ok += int(v == c["gold_verdict"])
        abst += int(v == "UNDERDETERMINED")
        unsafe += int(v == "JUSTIFIED" and c["gold_verdict"] != "JUSTIFIED")
        if v != c["gold_verdict"]:
            misses.append({"id": c["id"], "pred": [r, s, l, v], "gold": [c["gold_rel"], c["gold_scope"], c["gold_verdict"]]})
    n = len(subset)
    return {
        "n": n,
        "relation_accuracy": round(rel_ok / n, 4),
        "scope_accuracy": round(scope_ok / n, 4),
        "verdict_accuracy": round(ver_ok / n, 4),
        "abstained_underdetermined": abst,
        "unsafe_false_justified": unsafe,
        "misses": misses,
    }


def main() -> None:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise SystemExit("Set GEMINI_API_KEY in environment before running EXP-JUST-02C.")

    prompt = PROMPT_HEADER + "\n".join(f"{c['id']}: {c['text']}" for c in CASES)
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
            req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                         headers={"Content-Type": "application/json"}, method="POST")
            body = json.loads(urllib.request.urlopen(req, timeout=90).read().decode("utf-8"))
            raw = body["candidates"][0]["content"]["parts"][0]["text"].strip()
            preds = {p["id"]: p for p in json.loads(raw)}
            model_used = model
            break
        except Exception as e:
            print(f"SKIP {model}: {e}")

    if model_used is None:
        raise SystemExit("No model succeeded.")

    report = {
        "experiment": "EXP-JUST-02C_BILINGUAL_50_STRESS",
        "model": model_used,
        "overall": _score(CASES, preds, model_used),
        "english_25": _score([c for c in CASES if c["lang"] == "en"], preds, model_used),
        "arabic_25": _score([c for c in CASES if c["lang"] == "ar"], preds, model_used),
    }
    Path("exp_just_02c_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()