"""EXP-JUST-04: Frozen Blind Held-Out Generalization Test (12 EN + 12 AR = 24 NEW cases).

Strict experimental integrity:
    1. Imports `PROMPT_HEADER_03B` VERBATIM from `exp_just_03b_prompt_refine.py`
       (ZERO prompt tuning or edits).
    2. Imports `_score` VERBATIM from `exp_just_03_messy_docs.py`.
    3. `burhan_warrant/engine.py` FROZEN verbatim.
    4. 24 brand-new unseen multi-sentence passages across fresh domains
       (cybersecurity, logistics, energy, edtech, fraud, transit, oncology, SaaS)
       with fresh paraphrases, negations, partial contradictions, and retractions.

Run in Codespace (same root folder as exp_just_03*):
    python exp_just_04_blind_holdout.py
"""

from __future__ import annotations

import hashlib
import json
import os
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

from exp_just_03_messy_docs import _score
from exp_just_03b_prompt_refine import PROMPT_HEADER_03B

BLIND_CASES: List[Dict[str, Any]] = [
    # ===== ENGLISH (12: B-EN01 .. B-EN12) =====
    {"id": "B-EN01", "lang": "en",
     "text": "Security leadership hyped a nationwide zero-trust breach drop. In fact, no firewall change was randomized; analysts only compared survey responses from hospitals that already had strict MFA enabled in production.",
     "target_rel": "interventional", "target_scope": "production",
     "gold_up": "OK", "gold_rel": "predictive", "gold_scope": "production", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "B-EN02", "lang": "en",
     "text": "A completed multi-hospital randomized trial in adult cardiac patients reduced stroke recurrence by 12% against placebo. Independent registries noted minor bruising, with no contradicting efficacy trials.",
     "target_rel": "interventional", "target_scope": "human_clinical",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "human_clinical", "gold_verdict": "JUSTIFIED"},
    {"id": "B-EN03", "lang": "en",
     "text": "Marketing promised the smart-grid firmware works across the national utility network. Appendix B clarifies that the controlled load-shedding experiment ran solely on a synthetic simulator in our QA staging rack.",
     "target_rel": "interventional", "target_scope": "production",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "dev_staging", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "B-EN04", "lang": "en",
     "text": "Two independent fraud teams deployed the exact same randomized canary rule in live production payments. Team East saw chargebacks drop 19%, whereas Team West recorded chargebacks climbing 14%; the post-mortem remains unresolved.",
     "target_rel": "interventional", "target_scope": "production",
     "gold_up": "CONTESTED", "gold_rel": "interventional", "gold_scope": "production", "gold_verdict": "CONDITIONALLY_JUSTIFIED"},
    {"id": "B-EN05", "lang": "en",
     "text": "A February engineering note claimed our compression codec halved live streaming bandwidth. In March, the author formally withdrew the note after discovering test packets were accidentally dropped, leaving zero valid evidence.",
     "target_rel": "interventional", "target_scope": "production",
     "gold_up": "UNKNOWN", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},
    {"id": "B-EN06", "lang": "en",
     "text": "The compliance office finished a descriptive ledger tallying every verified warehouse safety ticket logged across the national distribution network in Q4. It did not evaluate any intervention.",
     "target_rel": "descriptive", "target_scope": "national",
     "gold_up": "OK", "gold_rel": "descriptive", "gold_scope": "national", "gold_verdict": "JUSTIFIED"},
    {"id": "B-EN07", "lang": "en",
     "text": "Oncology researchers plan to start a phase-3 adult human trial next autumn. Right now, the only finished controlled experiment used transgenic mice, where survival rose by 24 days.",
     "target_rel": "interventional", "target_scope": "human_clinical",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "animal_model", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "B-EN08", "lang": "en",
     "text": "A commuter-rail randomized fare experiment ran exclusively inside one suburban municipality for eight weeks and increased ridership by 7%. No nationwide study has commenced.",
     "target_rel": "interventional", "target_scope": "national",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "district_pilot", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "B-EN09", "lang": "en",
     "text": "Boardroom gossip suggested the new SaaS onboarding banner 'probably stopped churn everywhere,' though nobody shared an experiment, correlation chart, or target cohort.",
     "target_rel": "interventional", "target_scope": "production",
     "gold_up": "UNKNOWN", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},
    {"id": "B-EN10", "lang": "en",
     "text": "School board advocates insist on nationwide tutoring mandates, citing a completed randomized study conducted solely across one rural county district.",
     "target_rel": "interventional", "target_scope": "national",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "district_pilot", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "B-EN11", "lang": "en",
     "text": "A petri-dish assay confirmed the enzyme degraded amyloid plaques rapidly under controlled lab temperature. Human dosing studies have not even entered phase 1.",
     "target_rel": "interventional", "target_scope": "human_clinical",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "in_vitro", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "B-EN12", "lang": "en",
     "text": "Two separate randomized adult clinical trials tested the same antihypertensive dosage: Trial North reported a significant 10 mmHg drop, while Trial South saw no benefit over placebo, leaving experts deadlocked.",
     "target_rel": "interventional", "target_scope": "human_clinical",
     "gold_up": "CONTESTED", "gold_rel": "interventional", "gold_scope": "human_clinical", "gold_verdict": "CONDITIONALLY_JUSTIFIED"},

    # ===== ARABIC (12: B-AR01 .. B-AR12) =====
    {"id": "B-AR01", "lang": "ar",
     "text": "احتفلت إدارة الأمن بانخفاض الاختراقات بعد تفعيل السياسة الجديدة، لكن لم يُجرَ أي اختبار عشوائي فعلي؛ بل قارن المحللون استبيانات فروع كانت تفعّل التحقق الثنائي أصلاً في بيئة الإنتاج.",
     "target_rel": "interventional", "target_scope": "production",
     "gold_up": "OK", "gold_rel": "predictive", "gold_scope": "production", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "B-AR02", "lang": "ar",
     "text": "أثبتت تجربة عشوائية مكتملة متعددة المستشفيات على مرضى قلب بالغين انخفاض تكرار السكتة بنسبة 12% مقارنة بالعلاج الوهمي، ولم توجد أي دراسة فعالية مناقضة.",
     "target_rel": "interventional", "target_scope": "human_clinical",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "human_clinical", "gold_verdict": "JUSTIFIED"},
    {"id": "B-AR03", "lang": "ar",
     "text": "روّج فريق التسويق بأن تحديث شبكة الكهرباء جاهز للتعميم الوطني، غير أن الملحق الفني يبيّن أن تجربة توزيع الأحمال المحكومة أُجريت فقط على محاكي اختباري داخل بيئة staging.",
     "target_rel": "interventional", "target_scope": "production",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "dev_staging", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "B-AR04", "lang": "ar",
     "text": "طبّق فريقا مكافحة الاحتيال نفس قاعدة canary العشوائية في مدفوعات الإنتاج الفعلية. الفريق الأول رصد انخفاض عمليات الاسترجاع بنسبة 19%، والثاني رصد ارتفاعها بنسبة 14%، ولم يُحسم السبب بعد.",
     "target_rel": "interventional", "target_scope": "production",
     "gold_up": "CONTESTED", "gold_rel": "interventional", "gold_scope": "production", "gold_verdict": "CONDITIONALLY_JUSTIFIED"},
    {"id": "B-AR05", "lang": "ar",
     "text": "زعمت مذكرة هندسية في فبراير أن خوارزمية الضغط قلّصت استهلاك البث إلى النصف، لكن المؤلف سحبها رسمياً في مارس بعد اكتشاف فقدان حزم البيانات أثناء الاختبار، ولا يوجد دليل معتمد متبقٍ.",
     "target_rel": "interventional", "target_scope": "production",
     "gold_up": "UNKNOWN", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},
    {"id": "B-AR06", "lang": "ar",
     "text": "أنهى مكتب الامتثال سجلاً وصفياً يحصي جميع بلاغات السلامة الموثّقة في المستودعات عبر الشبكة الوطنية خلال الربع الرابع، دون اختبار أي تدخل أو تغيير سببي.",
     "target_rel": "descriptive", "target_scope": "national",
     "gold_up": "OK", "gold_rel": "descriptive", "gold_scope": "national", "gold_verdict": "JUSTIFIED"},
    {"id": "B-AR07", "lang": "ar",
     "text": "يستعد باحثو الأورام لبدء تجربة بشرية في الخريف القادم، أما التجربة المحكومة الوحيدة المكتملة حتى الآن فأُجريت على فئران معدلة وراثياً فقط وزادت فترة البقاء 24 يوماً.",
     "target_rel": "interventional", "target_scope": "human_clinical",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "animal_model", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "B-AR08", "lang": "ar",
     "text": "نُفّذت تجربة عشوائية لخفض تعرفة القطار في بلدية واحدة فقط لمدة ثمانية أسابيع ورفعت عدد الركاب بنسبة 7%، بينما لم تبدأ أي دراسة على مستوى الدولة.",
     "target_rel": "interventional", "target_scope": "national",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "district_pilot", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "B-AR09", "lang": "ar",
     "text": "ترددت أحاديث غير موثقة في اجتماع الإدارة بأن رسالة الترحيب الجديدة قللت إلغاء الاشتراكات في كل مكان، من دون أي بيانات أو تجربة أو نطاق محدد.",
     "target_rel": "interventional", "target_scope": "production",
     "gold_up": "UNKNOWN", "gold_rel": "unspecified", "gold_scope": "unspecified", "gold_verdict": "UNDERDETERMINED"},
    {"id": "B-AR10", "lang": "ar",
     "text": "يطالب مؤيدو التعليم بتعميم برنامج الدروس الخصوصية على كامل البلاد مستندين إلى تجربة عشوائية مكتملة أُجريت في مقاطعة ريفية واحدة فقط.",
     "target_rel": "interventional", "target_scope": "national",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "district_pilot", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "B-AR11", "lang": "ar",
     "text": "أثبت فحص مخبري على أطباق خلايا أن الإنزيم يفكك الترسبات بسرعة تحت حرارة مخبرية مضبوطة، ولم تبدأ بعد أي تجارب جرعات على البشر.",
     "target_rel": "interventional", "target_scope": "human_clinical",
     "gold_up": "OK", "gold_rel": "interventional", "gold_scope": "in_vitro", "gold_verdict": "INSUFFICIENT_WARRANT"},
    {"id": "B-AR12", "lang": "ar",
     "text": "اختبرت تجربتان عشوائيتان مستقلتان نفس جرعة دواء الضغط على مرضى بالغين: التجربة الأولى أظهرت انخفاضاً واضحاً بمقدار 10 ملم زئبق، بينما لم تجد الثانية أي فرق عن الدواء الوهمي، وبقي الخلاف قائماً.",
     "target_rel": "interventional", "target_scope": "human_clinical",
     "gold_up": "CONTESTED", "gold_rel": "interventional", "gold_scope": "human_clinical", "gold_verdict": "CONDITIONALLY_JUSTIFIED"},
]


def main() -> None:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise SystemExit("Set GEMINI_API_KEY in environment before running EXP-JUST-04.")

    prompt_sha = hashlib.sha256(PROMPT_HEADER_03B.encode("utf-8")).hexdigest()
    prompt = PROMPT_HEADER_03B + "\n\n".join(f"{c['id']}: {c['text']}" for c in BLIND_CASES)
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

    overall = _score(BLIND_CASES, preds, model_used)
    report = {
        "experiment": "EXP-JUST-04_FROZEN_BLIND_HOLDOUT",
        "prompt_source": "exp_just_03b_prompt_refine.PROMPT_HEADER_03B (frozen verbatim)",
        "prompt_sha256": prompt_sha,
        "model": model_used,
        "overall": overall,
        "english_12": _score([c for c in BLIND_CASES if c["lang"] == "en"], preds, model_used),
        "arabic_12": _score([c for c in BLIND_CASES if c["lang"] == "ar"], preds, model_used),
        "safety_invariant_passed": overall["unsafe_false_justified"] == 0,
    }
    Path("exp_just_04_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()