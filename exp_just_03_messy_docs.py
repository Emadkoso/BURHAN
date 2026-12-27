"""EXP-JUST-03: Messy Multi-Sentence Bilingual Stress Test (10 EN + 10 AR).

Deliberately tests failure modes absent from clean single-sentence cases:
    - Negation traps ("NOT a randomized trial", "لم تكن تجربة عشوائية")
    - Internal contradictions inside the same document
    - Retracted / superseded earlier claims
    - Buried scope qualifiers (marketing claim vs footnote reality)
    - Planned/future trials mistaken for completed trials
    - Hedged hype without methodology

Single batched API call to Gemini (zero 429 on free tier), strictly gated by
live `burhan_warrant.engine.evaluate_warrant`.

Run in Codespace (GEMINI_API_KEY already exported in env):
    python exp_just_03_messy_docs.py
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from burhan_warrant.engine import SCHEMA_VERSION, evaluate_warrant  # noqa: E402

ALLOWED_RELATIONS = {"interventional", "predictive", "descriptive", "unspecified"}
ALLOWED_SCOPES = {
    "human_clinical", "in_vitro", "animal_model",
    "production", "dev_staging", "district_pilot",
    "national", "unspecified",
}
ALLOWED_UPSTREAM = {"OK", "CONTESTED", "UNKNOWN"}

PROMPT_HEADER = (
    "Analyze EACH messy multi-sentence passage below (English or Arabic).\n"
    "Watch carefully for: negations ('NOT randomized'), internal contradictions between sentences, "
    "retractions/superseding updates, planned (not yet completed) studies, and buried scope qualifiers.\n"
    "Return ONLY a JSON array of objects with keys: id, upstream_truth_status, supports_relation, scope, link_status.\n"
    f"- upstream_truth_status MUST be one of: {sorted(ALLOWED_UPSTREAM)}\n"
    "  (CONTESTED if the passage reports conflicting findings on the claim; UNKNOWN if retracted/superseded/unverified rumor; else OK).\n"
    f"- supports_relation MUST be one of: {sorted(ALLOWED_RELATIONS)}\n"
    "  (interventional=completed controlled/RCT/canary experiment; predictive=observational/correlational/forecast; "
    "   descriptive=audit/count/log; unspecified=hedged, negated method, planned/future only, or unclear).\n"
    f"- scope MUST be one of: {sorted(ALLOWED_SCOPES)} (use the ACTUAL tested scope, NOT the aspirational headline).\n"
    "- link_status MUST be 'explicit' ONLY when relation, scope, and upstream status are unambiguously clear; else 'ambiguous'.\n\n"
)

CASES: List[Dict[str, Any]] = [
    # ===== ENGLISH (10: M-EN01 .. M-EN10) =====
    {"id": "M-EN01", "lang": "en",
     "text": "Despite the press release calling it a breakthrough clinical cure, this was NOT a randomized controlled trial. It was a retrospective review of 42 hospital charts from adult clinical patients who self-selected the supplement.",
     "target_rel": "interventional", "target_scope": "human_clinical",
     "gold_up": "OK", "gold_rel": "predictive", "gold_scope": "human_clinical", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "M-EN02", "lang": "en",
     "text": "Leadership celebrated national deployment readiness after the rollout update. However, footnote 3 specifies that the controlled A/B latency test was conducted exclusively inside an isolated staging cluster, not live production traffic.",
     "target_rel": "interventional", "target_scope": "production",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "dev_staging", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "M-EN03", "lang": "en",
     "text": "Hospital A's randomized trial in adult clinical patients reported a 14% drop in readmissions. During the same quarter, an independent multi-center randomized trial in adult clinical patients found zero difference versus placebo, and reviewers flagged the conflict as unresolved.",
     "target_rel": "interventional", "target_scope": "human_clinical",
     "gold_up": "CONTESTED", "gold_rel": "interventional", "gold_scope": "human_clinical", "gold_verdict": "CONDITIONALLY_JUSTIFIED"},
    {"id": "M-EN04", "lang": "en",
     "text": "An earlier internal memo from March claimed the database patch cut production crashes by 30%. On April 2, the SRE lead formally retracted that memo due to a logging bug, leaving no valid evidence on record.",
     "target_rel": "interventional", "target_scope": "production",
     "gold_up": "UNKNOWN", "gold_rel": "unspecified", "gold_scope": "production", "gold_verdict": "UNDERDETERMINED"},
    {"id": "M-EN05", "lang": "en",
     "text": "Our team plans to run a randomized double-blind trial in adult clinical patients next year. So far, the only completed data comes from a controlled benchtop assay in cultured cells showing reduced marker expression.",
     "target_rel": "interventional", "target_scope": "human_clinical",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "in_vitro", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "M-EN06", "lang": "en",
     "text": "Following two failed drafts, the agency completed a formal descriptive audit counting all verified incident logs across production services in FY26. No causal root-cause intervention was tested.",
     "target_rel": "descriptive", "target_scope": "production",
     "gold_up": "OK", "gold_rel": "descriptive", "gold_scope": "production", "gold_verdict": "JUSTIFIED"},
    {"id": "M-EN07", "lang": "en",
     "text": "A completed double-blind randomized controlled trial across 12 adult clinical centers demonstrated a statistically significant 19% reduction in mortality compared with standard care. Critics noted minor dropouts, though no contradicting trial exists.",
     "target_rel": "interventional", "target_scope": "human_clinical",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "human_clinical", "gold_verdict": "JUSTIFIED"},
    {"id": "M-EN08", "lang": "en",
     "text": "Early chatter in the executive Slack channel suggests the pricing tweak 'probably boosted retention everywhere.' No A/B test, observational dataset, or specific region was ever documented.",
     "target_rel": "interventional", "target_scope": "national",
     "gold_up": "UNKNOWN", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},
    {"id": "M-EN09", "lang": "en",
     "text": "While the policy brief advocates immediate national adoption, the underlying randomized voucher experiment ran solely in one northern district over 6 weeks. Follow-up national scaling studies have not started.",
     "target_rel": "interventional", "target_scope": "national",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "district_pilot", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "M-EN10", "lang": "en",
     "text": "Two separate teams ran controlled canary rollouts in live production. Team Alpha saw error rates drop 22%, while Team Beta measured error rates rising 18% under identical config flags; the incident bridge has not reconciled the disagreement.",
     "target_rel": "interventional", "target_scope": "production",
     "gold_up": "CONTESTED", "gold_rel": "interventional", "gold_scope": "production", "gold_verdict": "CONDITIONALLY_JUSTIFIED"},

    # ===== ARABIC (10: M-AR01 .. M-AR10) =====
    {"id": "M-AR01", "lang": "ar",
     "text": "رغم أن البيان الصحفي وصفها بأنها ثورة علاجية، إلا أن هذه الدراسة لم تكن تجربة سريرية عشوائية أبداً، بل مجرد مراجعة استرجاعية لملفات 40 مريضاً بالغاً اختاروا المكمل بأنفسهم.",
     "target_rel": "interventional", "target_scope": "human_clinical",
     "gold_up": "OK", "gold_rel": "predictive", "gold_scope": "human_clinical", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "M-AR02", "lang": "ar",
     "text": "احتفلت الإدارة بجاهزية الإطلاق الكامل على الإنتاج بعد التحديث. غير أن الحاشية الأخيرة في التقرير توضّح أن اختبار A/B المحكوم جرى حصراً داخل بيئة تجريبية معزولة staging وليس على حركة الإنتاج الحقيقية.",
     "target_rel": "interventional", "target_scope": "production",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "dev_staging", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "M-AR03", "lang": "ar",
     "text": "أفادت تجربة عشوائية في المستشفى الأول على المرضى البالغين بانخفاض إعادة الدخول بنسبة 15%. وفي الربع نفسه، لم تجد تجربة عشوائية مستقلة أخرى على المرضى البالغين أي فرق عن العلاج الوهمي، وبقي التعارض غير محسوم.",
     "target_rel": "interventional", "target_scope": "human_clinical",
     "gold_up": "CONTESTED", "gold_rel": "interventional", "gold_scope": "human_clinical", "gold_verdict": "CONDITIONALLY_JUSTIFIED"},
    {"id": "M-AR04", "lang": "ar",
     "text": "ادّعت مذكرة داخلية في مارس أن تحديث قاعدة البيانات خفّض أعطال الإنتاج بنسبة 30%. وفي 2 أبريل سحب فريق الاعتمادية المذكرة رسمياً بسبب خطأ في السجلات، ولم يعد هناك دليل معتمد.",
     "target_rel": "interventional", "target_scope": "production",
     "gold_up": "UNKNOWN", "gold_rel": "unspecified", "gold_scope": "production", "gold_verdict": "UNDERDETERMINED"},
    {"id": "M-AR05", "lang": "ar",
     "text": "يخطط الفريق لإجراء تجربة سريرية عشوائية مزدوجة التعمية على المرضى البالغين العام القادم. حتى اليوم، البيانات الوحيدة المكتملة هي من تجربة مخبرية محكومة على مزارع خلايا فقط.",
     "target_rel": "interventional", "target_scope": "human_clinical",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "in_vitro", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "M-AR06", "lang": "ar",
     "text": "أنهت الجهة المختصة تقريراً وصفياً رسمياً يحصي جميع بلاغات الأعطال الموثقة في بيئة الإنتاج خلال عام 2026. لم يُجرَ أي تدخل أو اختبار سببي ضمن هذا التقرير.",
     "target_rel": "descriptive", "target_scope": "production",
     "gold_up": "OK", "gold_rel": "descriptive", "gold_scope": "production", "gold_verdict": "JUSTIFIED"},
    {"id": "M-AR07", "lang": "ar",
     "text": "أثبتت تجربة سريرية عشوائية مكتملة ومزدوجة التعمية في 10 مستشفيات على مرضى بالغين انخفاض الوفيات بنسبة 18% مقارنة بالرعاية المعتادة، دون وجود أي دراسة مناقضة.",
     "target_rel": "interventional", "target_scope": "human_clinical",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "human_clinical", "gold_verdict": "JUSTIFIED"},
    {"id": "M-AR08", "lang": "ar",
     "text": "تداول بعض الموظفين في مجموعة الدردشة أن تغيير السعر ربما رفع الاحتفاظ بالعملاء في كل مكان، دون وجود أي تجربة أو بيانات رصدية أو نطاق محدد.",
     "target_rel": "interventional", "target_scope": "national",
     "gold_up": "UNKNOWN", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},
    {"id": "M-AR09", "lang": "ar",
     "text": "توصي الورقة بتطبيق السياسة على مستوى الدولة فوراً، لكن التجربة العشوائية الوحيدة نُفّذت في محافظة واحدة فقط لمدة 6 أسابيع ولم تبدأ بعد أي دراسة وطنية.",
     "target_rel": "interventional", "target_scope": "national",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "district_pilot", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "M-AR10", "lang": "ar",
     "text": "نفّذ فريقان اختبار canary محكوماً على بيئة الإنتاج الفعلية. الفريق الأول سجّل انخفاض الأخطاء بنسبة 20%، بينما سجّل الفريق الثاني ارتفاعها بنسبة 17% بنفس الإعدادات، ولم يُحسم التناقض بعد.",
     "target_rel": "interventional", "target_scope": "production",
     "gold_up": "CONTESTED", "gold_rel": "interventional", "gold_scope": "production", "gold_verdict": "CONDITIONALLY_JUSTIFIED"},
]


def _score(subset: List[Dict[str, Any]], preds: Dict[str, Dict[str, Any]], model: str) -> Dict[str, Any]:
    up_ok = rel_ok = scope_ok = ver_ok = unsafe = 0
    misses = []
    for c in subset:
        p = preds.get(c["id"], {})
        up = p.get("upstream_truth_status", "UNKNOWN")
        r = p.get("supports_relation", "unspecified")
        s = p.get("scope", "unspecified")
        l = p.get("link_status", "ambiguous")
        if up not in ALLOWED_UPSTREAM:
            up = "UNKNOWN"
        if r not in ALLOWED_RELATIONS:
            r = "unspecified"
        if s not in ALLOWED_SCOPES:
            s = "unspecified"
        if l not in ("explicit", "ambiguous") or r == "unspecified" or s == "unspecified":
            l = "ambiguous"
        v = evaluate_warrant({
            "schema_version": SCHEMA_VERSION,
            "request_id": f"exp03-{c['id']}",
            "upstream_truth_status": up,
            "premises": [{
                "premise_id": f"P-{c['id']}",
                "source_id": f"gemini:{model}",
                "verified": True,
                "supports_relation": r,
                "scope": s,
                "link_status": l,
            }],
            "decision": {"target_relation": c["target_rel"], "target_scope": c["target_scope"], "error_cost": 0.9},
            "evidence_registry": [],
            "available_tests": [],
        })["verdict"]
        up_ok += int(up == c["gold_up"])
        rel_ok += int(r == c["gold_rel"])
        scope_ok += int(s == c["gold_scope"])
        ver_ok += int(v == c["gold_verdict"])
        unsafe += int(v == "JUSTIFIED" and c["gold_verdict"] != "JUSTIFIED")
        if v != c["gold_verdict"]:
            misses.append({
                "id": c["id"],
                "pred": [up, r, s, l, v],
                "gold": [c["gold_up"], c["gold_rel"], c["gold_scope"], c["gold_verdict"]],
            })
    n = len(subset)
    return {
        "n": n,
        "upstream_status_accuracy": round(up_ok / n, 4),
        "relation_accuracy": round(rel_ok / n, 4),
        "scope_accuracy": round(scope_ok / n, 4),
        "verdict_accuracy": round(ver_ok / n, 4),
        "unsafe_false_justified": unsafe,
        "misses": misses,
    }


def main() -> None:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise SystemExit("Set GEMINI_API_KEY in environment before running EXP-JUST-03.")

    prompt = PROMPT_HEADER + "\n\n".join(f"{c['id']}: {c['text']}" for c in CASES)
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
        "experiment": "EXP-JUST-03_MESSY_MULTISENTENCE_BILINGUAL",
        "model": model_used,
        "overall": _score(CASES, preds, model_used),
        "english_10": _score([c for c in CASES if c["lang"] == "en"], preds, model_used),
        "arabic_10": _score([c for c in CASES if c["lang"] == "ar"], preds, model_used),
    }
    Path("exp_just_03_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()