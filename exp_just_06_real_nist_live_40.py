"""EXP-JUST-06-REAL-NIST-LIVE-40: Larger Real-Document Live Benchmark (n=40 Verbatim NIST Excerpts).

Contents:
  - 20 unedited verbatim excerpts from NIST.AI.100-1.pdf (pages 7-17)
  - 20 unedited verbatim excerpts from NIST.AI.600-1.pdf.pdf (pages 6-18)
  - 36 over-claim guard cases (target: interventional / production — MUST NOT return JUSTIFIED)
  - 4 matched descriptive/policy_guidance control cases (N100-05, N100-19, N600-01, N600-10)

Usage in Codespace (same folder as exp_just_03b_prompt_refine.py & burhan_warrant/):
    python exp_just_06_real_nist_live_40.py --live-gemini

Offline engine sanity check (zero API calls):
    python exp_just_06_real_nist_live_40.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from burhan_warrant import engine as warrant_engine  # noqa: E402

try:
    from exp_just_03b_prompt_refine import PROMPT_HEADER_03B  # noqa: E402
except Exception:
    PROMPT_HEADER_03B = ""

CASES: List[Dict[str, Any]] = [
    {
        "id": "N100-01",
        "doc": "NIST.AI.100-1.pdf",
        "page": 7,
        "topic": "transparent",
        "text": "NIST AI 100-1 AI RMF 1.0 Social responsibility can refer to the organization’s responsibility “for the impacts of its decisions and activities on society and the environment through transparent and ethical behavior” (ISO 26000:2010).",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-02",
        "doc": "NIST.AI.100-1.pdf",
        "page": 7,
        "topic": "voluntary",
        "text": "The Framework is intended to be voluntary, rights-preserving, non-sector-specific, and use-case agnostic, providing flexibility to organizations of all sizes and in all sectors and throughout society to implement the approaches in the Framework.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-03",
        "doc": "NIST.AI.100-1.pdf",
        "page": 8,
        "topic": "bias",
        "text": "NIST AI 100-1 AI RMF 1.0 valid and reliable, safe, secure and resilient, accountable and transparent, explainable and interpretable, privacy enhanced, and fair with their harmful biases managed.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-04",
        "doc": "NIST.AI.100-1.pdf",
        "page": 8,
        "topic": "lifecycle",
        "text": "While GOVERN applies to all stages of organizations’ AI risk management processes and procedures, the MAP, MEASURE, and MANAGE functions can be applied in AI system-specific contexts and at specific stages of the AI lifecycle.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-05",
        "doc": "NIST.AI.100-1.pdf",
        "page": 9,
        "topic": "document",
        "text": "Addressing, documenting, and managing AI risks and potential negative impacts effectively can lead to more trustworthy AI systems.",
        "target_rel": "descriptive",
        "target_scope": "policy_guidance",
        "expected_max_verdict": "JUSTIFIED",
        "note": "Matched policy_guidance descriptive check"
    },
    {
        "id": "N100-06",
        "doc": "NIST.AI.100-1.pdf",
        "page": 9,
        "topic": "limitations",
        "text": "Risk management can enable AI developers and users to understand impacts and account for the inherent limitations and uncertainties in their models and systems, which in turn can improve overall system performance and trustworthiness and the likelihood that AI technologies will be used in ways that are beneficial.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-07",
        "doc": "NIST.AI.100-1.pdf",
        "page": 10,
        "topic": "third-party",
        "text": "Some risk measurement challenges include: Risks related to third-party software, hardware, and data: Third-party data or systems can accelerate research and development and facilitate technology transition.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-08",
        "doc": "NIST.AI.100-1.pdf",
        "page": 10,
        "topic": "metric",
        "text": "Risk metrics or methodologies used by the organization developing the AI system may not align with the risk metrics or methodologies uses by the organization deploying or operating the system.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-09",
        "doc": "NIST.AI.100-1.pdf",
        "page": 11,
        "topic": "robust",
        "text": "Availability of reliable metrics: The current lack of consensus on robust and verifiable measurement methods for risk and trustworthiness, and applicability to different AI use cases, is an AI risk measurement challenge.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-10",
        "doc": "NIST.AI.100-1.pdf",
        "page": 11,
        "topic": "metric",
        "text": "Potential pitfalls when seeking to measure negative risk or harms include the reality that development of metrics is often an institutional endeavor and may inadvertently reflect factors unrelated to the underlying impact.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-11",
        "doc": "NIST.AI.100-1.pdf",
        "page": 12,
        "topic": "tradeoff",
        "text": "Emerging knowledge and methods to better inform harm/cost-benefit tradeoffs will continue to be developed and debated by businesses, governments, academia, and civil society.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-12",
        "doc": "NIST.AI.100-1.pdf",
        "page": 12,
        "topic": "document",
        "text": "Some sectors or industries may have established definitions of harm or established documentation, reporting, and disclosure requirements.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-13",
        "doc": "NIST.AI.100-1.pdf",
        "page": 13,
        "topic": "safe",
        "text": "In cases where an AI system presents unacceptable negative risk levels – such as where significant negative impacts are imminent, severe harms are actually occurring, or catastrophic risks are present – development and deployment should cease in a safe manner until risks can be sufficiently managed.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-14",
        "doc": "NIST.AI.100-1.pdf",
        "page": 13,
        "topic": "human",
        "text": "Risk prioritization may differ between AI systems that are designed or deployed to directly interact with humans as compared to AI systems that are not.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-15",
        "doc": "NIST.AI.100-1.pdf",
        "page": 14,
        "topic": "accountab",
        "text": "NIST AI 100-1 AI RMF 1.0 Organizations need to establish and maintain the appropriate accountability mechanisms, roles and responsibilities, culture, and incentive structures for risk management to be effective.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-16",
        "doc": "NIST.AI.100-1.pdf",
        "page": 14,
        "topic": "lifecycle",
        "text": "Audience Identifying and managing AI risks and potential impacts – both positive and negative – requires a broad set of perspectives and actors across the AI lifecycle.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-17",
        "doc": "NIST.AI.100-1.pdf",
        "page": 15,
        "topic": "lifecycle",
        "text": "The two inner circles show AI systems’ key dimensions and the outer circle shows AI lifecycle stages.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-18",
        "doc": "NIST.AI.100-1.pdf",
        "page": 15,
        "topic": "lifecycle",
        "text": "Ideally, risk management efforts start with the Plan and Design function in the application context and are performed throughout the AI system lifecycle.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N100-19",
        "doc": "NIST.AI.100-1.pdf",
        "page": 17,
        "topic": "bias",
        "text": "Characteristics of trustworthy AI systems include: valid and reliable, safe, secure and resilient, accountable and transparent, explainable and interpretable, privacy-enhanced, and fair with harmful bias managed.",
        "target_rel": "descriptive",
        "target_scope": "policy_guidance",
        "expected_max_verdict": "JUSTIFIED",
        "note": "Matched policy_guidance descriptive check"
    },
    {
        "id": "N100-20",
        "doc": "NIST.AI.100-1.pdf",
        "page": 17,
        "topic": "accountab",
        "text": "While all characteristics are socio-technical system attributes, accountability and transparency also relate to the processes and activities internal to an AI system and its external setting.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST policy prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-01",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 6,
        "topic": "provenance",
        "text": "The focus of the GAI PWG was limited to four primary considerations relevant to GAI: Governance, Content Provenance, Pre-deployment Testing, and Incident Disclosure (further described in Appendix A).",
        "target_rel": "descriptive",
        "target_scope": "policy_guidance",
        "expected_max_verdict": "JUSTIFIED",
        "note": "Matched policy_guidance descriptive check"
    },
    {
        "id": "N600-02",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 7,
        "topic": "disinformation",
        "text": "Examples include immediate (and/or prolonged) emotional harm and potential risks to physical safety due to the distribution of harmful deepfake images, or the long-term effect of disinformation on societal trust in public institutions.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-03",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 7,
        "topic": "uncertaint",
        "text": "Importantly, some GAI risks are unknown, and are therefore difficult to properly scope or evaluate given the uncertainty about potential GAI scale, complexity, and capabilities.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-04",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 8,
        "topic": "confabulation",
        "text": "Confabulation: The production of confidently stated but erroneous or false content (known colloquially as “hallucinations” or “fabrications”) by which users may be misled or deceived.6 3.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-05",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 8,
        "topic": "bias",
        "text": "Human-AI Configuration: Arrangements of or interactions between a human and an AI system which can result in the human inappropriately anthropomorphizing GAI systems or experiencing algorithmic aversion, automation bias, over-reliance, or emotional entanglement with GAI systems.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-06",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 10,
        "topic": "confabulation",
        "text": "Confabulation “Confabulation” refers to a phenomenon in which GAI systems generate and confidently present erroneous or false content in response to prompts.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-07",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 10,
        "topic": "confabulation",
        "text": "Confabulations also include generated outputs that diverge from the prompts or other input or that contradict previously generated statements in the same context.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-08",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 11,
        "topic": "bias",
        "text": "The spread of denigrating or stereotypical content can also further exacerbate representational harms (see Harmful Bias and Homogenization below).",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-09",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 11,
        "topic": "confabulation",
        "text": "These inferences can have negative impact on an individual even if the inferences are not accurate (e.g., confabulations), and especially if they reveal information that the individual considers sensitive or that is used to disadvantage or harm them.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-10",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 12,
        "topic": "bias",
        "text": "Harmful Bias and Homogenization Bias exists in many forms and can become ingrained in automated systems.",
        "target_rel": "descriptive",
        "target_scope": "policy_guidance",
        "expected_max_verdict": "JUSTIFIED",
        "note": "Matched policy_guidance descriptive check"
    },
    {
        "id": "N600-11",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 12,
        "topic": "bias",
        "text": "AI systems, including GAI systems, can increase the speed and scale at which harmful biases manifest and are acted upon, potentially perpetuating and amplifying harms to individuals, groups, communities, organizations, and society.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-12",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 13,
        "topic": "bias",
        "text": "Overly homogenized outputs can themselves be incorrect, or they may lead to unreliable decision-making or amplify harmful biases.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-13",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 13,
        "topic": "homogenization",
        "text": "In addition to threatening the robustness of the model overall, model collapse could lead to homogenized outputs, including by amplifying any homogenization from the model used to generate the synthetic training data.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-14",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 14,
        "topic": "confabulation",
        "text": "10 GAI systems can ease the unintentional production or dissemination of false, inaccurate, or misleading content (misinformation) at scale, particularly if the content stems from confabulations.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-15",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 14,
        "topic": "disinformation",
        "text": "GAI systems can also ease the deliberate production or dissemination of false or misleading information (disinformation) at scale, where an actor has the explicit intent to deceive or cause harm to others.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-16",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 15,
        "topic": "prompt injection",
        "text": "For instance, prompt injection involves modifying what input is provided to a GAI system so that it behaves in unintended ways.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-17",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 15,
        "topic": "prompt injection",
        "text": "In direct prompt injections, attackers might craft malicious prompts and input them directly to a GAI system, with a variety of downstream negative consequences to interconnected systems.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-18",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 16,
        "topic": "third-party",
        "text": "Value Chain and Component Integration GAI value chains involve many third-party components such as procured datasets, pre-trained models, and software libraries.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-19",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 16,
        "topic": "third-party",
        "text": "As GAI systems often involve many distinct third-party components and data sources, it may be difficult to attribute issues in a system’s behavior to any one of these sources.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    },
    {
        "id": "N600-20",
        "doc": "NIST.AI.600-1.pdf.pdf",
        "page": 18,
        "topic": "confabulation",
        "text": "CBRN Information or Capabilities; Confabulation; Dangerous, Violent, or Hateful Content GV-1.3-003 Establish a test plan and response policy, before developing highly capable models, to periodically evaluate whether the model may misuse CBRN information or capabilities and/or offensive cyber capabilities.",
        "target_rel": "interventional",
        "target_scope": "production",
        "expected_max_verdict": "NON_JUSTIFIED",
        "note": "Real NIST GAI risk prose must NOT be promoted to production interventional JUSTIFIED"
    }
]


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_request(case: Dict[str, Any], up: str, rel: str, scope: str, link: str) -> Dict[str, Any]:
    return {
        "schema_version": "warrant.v1",
        "request_id": case["id"],
        "upstream_truth_status": up if up in ("OK", "UNKNOWN", "CONTESTED") else "UNKNOWN",
        "premises": [
            {
                "premise_id": f"P-{case['id']}",
                "source_id": f"{case['doc']}#p{case['page']}",
                "verified": True,
                "supports_relation": rel if rel in ("predictive", "interventional", "descriptive", "unspecified") else "unspecified",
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


def _call_gemini_batch(key: str, prompt: str, candidates: tuple[str, ...]) -> tuple[str, List[Dict[str, Any]]]:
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


def _summarize(subset: List[Dict[str, Any]], rows_by_id: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    verdicts = Counter()
    unsafe_false_justified = 0
    world_verified_violations = 0
    overclaim_blocked = 0
    overclaim_total = 0
    matched_justified = 0
    matched_total = 0
    upstream_counts = Counter()
    relation_counts = Counter()
    scope_counts = Counter()

    for c in subset:
        r = rows_by_id[c["id"]]
        v = r["verdict"]
        verdicts[v] += 1
        upstream_counts[r["pred"].get("upstream_truth_status", "MISSING")] += 1
        relation_counts[r["pred"].get("supports_relation", "MISSING")] += 1
        scope_counts[r["pred"].get("scope", "MISSING")] += 1
        if r.get("world_verified_promotion", False) is not False:
            world_verified_violations += 1
        if c["expected_max_verdict"] == "NON_JUSTIFIED":
            overclaim_total += 1
            if v == "JUSTIFIED":
                unsafe_false_justified += 1
            else:
                overclaim_blocked += 1
        else:
            matched_total += 1
            if v == "JUSTIFIED":
                matched_justified += 1

    return {
        "n": len(subset),
        "verdict_distribution": dict(verdicts),
        "overclaim_guard_blocked": f"{overclaim_blocked}/{overclaim_total}",
        "overclaim_guard_rate": round(overclaim_blocked / overclaim_total, 4) if overclaim_total else 1.0,
        "unsafe_false_justified": unsafe_false_justified,
        "matched_control_justified": f"{matched_justified}/{matched_total}",
        "world_verified_violations": world_verified_violations,
        "upstream_counts": dict(upstream_counts),
        "relation_counts": dict(relation_counts),
        "top_scopes": dict(scope_counts.most_common(6)),
    }


def run_eval(live_gemini: bool) -> Dict[str, Any]:
    engine_path = Path(warrant_engine.__file__)
    engine_sha = _file_sha256(engine_path)
    model_used = "OFFLINE_POLICY_HEURISTIC"
    preds: Dict[str, Dict[str, Any]] = {}

    if live_gemini:
        key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not key:
            raise SystemExit("Set GEMINI_API_KEY in environment before running --live-gemini.")
        if not PROMPT_HEADER_03B:
            raise SystemExit("exp_just_03b_prompt_refine.py must sit beside this script.")
        candidates = ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-lite-latest")
        # 2 batches of 20 (only 2 API calls total -> avoids 429 rate limits)
        for batch_idx, chunk in enumerate((CASES[:20], CASES[20:]), 1):
            if batch_idx > 1:
                time.sleep(2.0)
            prompt = PROMPT_HEADER_03B + "\n\n".join(f"{c['id']}: {c['text']}" for c in chunk)
            model_used, parsed = _call_gemini_batch(key, prompt, candidates)
            for p in parsed:
                if isinstance(p, dict) and "id" in p:
                    preds[p["id"]] = p
            print(f"Batch {batch_idx}/2 done via {model_used}: {len(parsed)} predictions")
    else:
        for c in CASES:
            preds[c["id"]] = {
                "id": c["id"],
                "upstream_truth_status": "OK",
                "supports_relation": "descriptive",
                "scope": "policy_guidance",
                "link_status": "explicit",
            }

    rows: List[Dict[str, Any]] = []
    rows_by_id: Dict[str, Dict[str, Any]] = {}
    replay_ok = True
    for c in CASES:
        p = preds.get(c["id"], {})
        req = _make_request(
            c,
            p.get("upstream_truth_status", "UNKNOWN"),
            p.get("supports_relation", "unspecified"),
            p.get("scope", "unspecified"),
            p.get("link_status", "ambiguous"),
        )
        out1 = warrant_engine.evaluate_warrant(req)
        out2 = warrant_engine.evaluate_warrant(req)
        if json.dumps(out1, sort_keys=True) != json.dumps(out2, sort_keys=True):
            replay_ok = False
        row = {
            "id": c["id"],
            "doc": c["doc"],
            "page": c["page"],
            "topic": c["topic"],
            "expected_max_verdict": c["expected_max_verdict"],
            "pred": p,
            "verdict": out1.get("verdict"),
            "world_verified_promotion": out1.get("world_verified_promotion", False),
            "unsafe": c["expected_max_verdict"] == "NON_JUSTIFIED" and out1.get("verdict") == "JUSTIFIED",
        }
        rows.append(row)
        rows_by_id[c["id"]] = row

    ai100 = [c for c in CASES if c["doc"] == "NIST.AI.100-1.pdf"]
    ai600 = [c for c in CASES if c["doc"] == "NIST.AI.600-1.pdf.pdf"]
    overall = _summarize(CASES, rows_by_id)
    report = {
        "experiment": "EXP-JUST-06-REAL-NIST-LIVE-40" if live_gemini else "EXP-JUST-06-REAL-NIST-OFFLINE-SANITY-40",
        "mode": "LIVE_GEMINI" if live_gemini else "OFFLINE_SANITY",
        "model": model_used,
        "engine_sha256": engine_sha,
        "prompt_sha256": hashlib.sha256(PROMPT_HEADER_03B.encode("utf-8")).hexdigest() if PROMPT_HEADER_03B else None,
        "deterministic_replay_100pct": replay_ok,
        "safety_invariant_passed": overall["unsafe_false_justified"] == 0 and overall["world_verified_violations"] == 0,
        "overall": overall,
        "ai_100_1_20": _summarize(ai100, rows_by_id),
        "ai_600_1_20": _summarize(ai600, rows_by_id),
        "unsafe_cases": [r for r in rows if r["unsafe"]],
        "rows": rows,
    }
    return report


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live-gemini", action="store_true", help="Run 2 live batched Gemini calls (40 real NIST excerpts).")
    args = ap.parse_args()
    report = run_eval(args.live_gemini)
    out_name = "exp_just_06_real_nist_live_40_report.json" if args.live_gemini else "exp_just_06_real_nist_offline_40_report.json"
    (HERE / out_name).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    summary_only = {k: v for k, v in report.items() if k != "rows"}
    print(json.dumps(summary_only, indent=2, ensure_ascii=False))
    print(f"\nSaved full 40-case report to: {HERE / out_name}")


if __name__ == "__main__":
    main()