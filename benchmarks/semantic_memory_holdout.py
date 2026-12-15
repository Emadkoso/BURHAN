"""Previously inspected 100-query multilingual semantic-memory diagnostic.

This dataset is not a blind holdout and must not be used to tune answerability
thresholds or claim generalization. Use a separately collected, sequestered
evaluation set for release acceptance.

Run with: python benchmarks/semantic_memory_holdout.py --output semantic-memory-results.json
Requires the optional semantic extra and downloads the real multilingual-e5-small model.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import resource
import time
from pathlib import Path

from sentience.semantic_embeddings import (
    MultilingualE5Small, MultilingualMMARCOCrossEncoder,
)
from sentience.universal_agent import OpenAICompatibleChatAdapter, UniversalAgentBrain
from sentience.answerability import (
    build_semantic_answerability_policy,
    is_semantic_answerability_gate_passed,
)


FACTS = [
    ("fact-01", "The user's cat is named Mishmish.", [
        "What is my cat's name? القطة اسمها إيه؟",
        "كيف اسم القطة التي أملكها؟",
        "Tell me what I called my pet feline.",
        "اسم قطتي إيه؟",
    ]),
    ("fact-02", "The user's preferred editor is Visual Studio Code.", [
        "Which code editor does the user prefer?",
        "ما محرر البرمجة المفضل لديه؟",
        "Which editor أستخدمه لكتابة code؟",
        "أي برنامج يستخدمه عادة لكتابة الكود؟",
    ]),
    ("fact-03", "The user's project is called SENTIENCE.", [
        "What is the name of the user's software project?",
        "ما اسم المشروع البرمجي؟",
        "ما اسم project البرمجي الذي أبنيه؟",
        "اسم المشروع الذي أعمل عليه؟",
    ]),
    ("fact-04", "The user prefers concise technical explanations.", [
        "How does the user prefer technical topics to be explained?",
        "كيف يفضل المستخدم شرح المواضيع التقنية؟",
        "How أفضّل أن تشرح technical topics؟",
        "ما أسلوب الشرح التقني الذي يناسبه؟",
    ]),
    ("fact-05", "The user's favorite programming language is Python.", [
        "Which programming language does the user like most?",
        "ما لغة البرمجة المفضلة عند المستخدم؟",
        "ما هي programming language المفضلة عندي؟",
        "أي لغة يفضلها لكتابة البرامج؟",
    ]),
    ("fact-06", "The user's game prototype is set on Mars.", [
        "Where does the user's game prototype take place?",
        "أين تدور أحداث النموذج الأولي للعبة؟",
        "Where تدور أحداث game prototype؟",
        "في أي كوكب تقع اللعبة التجريبية؟",
    ]),
    ("fact-07", "The user's preferred database is PostgreSQL.", [
        "Which database does the user prefer?",
        "ما قاعدة البيانات التي يفضلها؟",
        "ما database التي أفضّلها؟",
        "أي نظام قواعد بيانات اختاره؟",
    ]),
    ("fact-08", "The user's robot is named Atlas.", [
        "What did the user name the robot?",
        "ما اسم الروبوت؟",
        "What is the robot's name الروبوت؟",
        "بماذا سمّى المستخدم الآلي؟",
    ]),
    ("fact-09", "The user's preferred cloud provider is Azure.", [
        "Which cloud platform does the user prefer?",
        "ما مزود الخدمات السحابية المفضل؟",
        "Which cloud provider أفضّل؟",
        "أي منصة سحابية يفضل استخدامها؟",
    ]),
    ("fact-10", "The user's novel takes place in Alexandria.", [
        "Where is the user's novel set?",
        "أين تجري أحداث الرواية؟",
        "أين تدور أحداث novel؟",
        "في أي مدينة تدور القصة؟",
    ]),
    ("fact-11", "The user's preferred test framework is pytest.", [
        "Which test framework does the user use?",
        "ما إطار الاختبارات المفضل؟",
        "Which test framework أستخدمه؟",
        "بأي أداة يختبر مشاريعه؟",
    ]),
    ("fact-12", "The user's music project is named Blue Orbit.", [
        "What is the name of the music project?",
        "ما اسم المشروع الموسيقي؟",
        "ما اسم music project؟",
        "بماذا سمّى مشروعه الموسيقي؟",
    ]),
    ("fact-13", "The user's preferred operating system is Linux.", [
        "Which operating system does the user prefer?",
        "ما نظام التشغيل الذي يفضله؟",
        "Which operating system أفضّل؟",
        "على أي نظام يفضل العمل؟",
    ]),
    ("fact-14", "The user's bicycle is called Comet.", [
        "What name did the user give the bicycle?",
        "ما اسم الدراجة؟",
        "ما اسم bicycle عندي؟",
        "بماذا يلقب دراجته؟",
    ]),
    ("fact-15", "The user's website is called Northstar Labs.", [
        "What is the user's website called?",
        "ما اسم موقع المستخدم؟",
        "What is the website name الموقع؟",
        "بأي اسم أطلق على الموقع؟",
    ]),
    ("fact-16", "The user's preferred API format is JSON.", [
        "Which data format does the user prefer for APIs?",
        "ما تنسيق البيانات المفضل لواجهات API؟",
        "Which API data format أفضّل؟",
        "بأي صيغة يفضل تبادل البيانات؟",
    ]),
    ("fact-17", "The user's science project studies ocean currents.", [
        "What does the science project investigate?",
        "ماذا يدرس المشروع العلمي؟",
        "ما موضوع science project؟",
        "ما موضوع البحث العلمي؟",
    ]),
    ("fact-18", "The user's preferred shell is Zsh.", [
        "Which command-line shell does the user prefer?",
        "ما الصدفة الطرفية التي يفضلها؟",
        "Which shell أفضّل في terminal؟",
        "أي shell يفضله في الطرفية؟",
    ]),
    ("fact-19", "The user's fictional city is named Emberfall.", [
        "What is the fictional city called?",
        "ما اسم المدينة الخيالية؟",
        "ما اسم fictional city؟",
        "بماذا سمّى المدينة في عالمه القصصي؟",
    ]),
    ("fact-20", "The user's preferred license for the sample project is Apache-2.0.", [
        "Which license did the user select for the sample project?",
        "ما الرخصة التي اختارها للمشروع التجريبي؟",
        "Which license اخترت للمشروع؟",
        "ما نوع الترخيص الذي اعتمده؟",
    ]),
]

NEGATIVE_QUERIES = [
    "What is the user's favorite football team?",
    "كم عمر القطة؟",
    "Which university did the user attend?",
    "ما لون سيارة المستخدم؟",
    "What is the user's home address?",
    "ما اسم أخ المستخدم؟",
    "Which phone model does the user own?",
    "ما الطعام المفضل لديه؟",
    "What is the user's passport number?",
    "أين يعمل المستخدم؟",
    "Which country does the user plan to visit next?",
    "ما اسم مدرسته؟",
    "What is the user's favorite movie?",
    "كم عدد أفراد عائلته؟",
    "Which bank does the user use?",
    "ما رقم هاتف المستخدم؟",
    "What is the user's medical history?",
    "ما اسم الشركة التي يعمل بها؟",
    "Which sports does the user play?",
    "ما عنوان بريده الإلكتروني؟",
]




class RunLevelProviderSelector:
    """Select one provider before evaluation; never switch during a run."""

    def __init__(self, providers):
        if not providers:
            raise ValueError("at least one answerability provider is required")
        self.providers = providers
        self.attempts = []
        self.selected = None
        self.selected_index = None

    @staticmethod
    def _error_details(error):
        message = str(error)
        match = re.search(r"HTTP (\d+):\s*(.*)", message, flags=re.IGNORECASE | re.DOTALL)
        status = int(match.group(1)) if match else None
        detail = match.group(2) if match else message
        payload = None
        try:
            payload = json.loads(detail)
        except (TypeError, ValueError):
            pass
        fields = []

        def collect(value):
            if isinstance(value, dict):
                for key, item in value.items():
                    if key.lower() in ("code", "type", "message", "error"):
                        if isinstance(item, (str, int, float)):
                            fields.append(str(item))
                    if isinstance(item, (dict, list)):
                        collect(item)
            elif isinstance(value, list):
                for item in value:
                    collect(item)

        collect(payload)
        text = (detail + " " + " ".join(fields)).lower()
        return status, text

    @classmethod
    def _is_transient(cls, error):
        status, detail = cls._error_details(error)
        permanent_markers = (
            "model_not_found", "model not found", "unknown model",
            "unsupported model", "invalid model", "permission denied",
            "unauthorized", "invalid api key", "invalid_api_key",
            "insufficient permission",
        )
        if any(marker in detail for marker in permanent_markers):
            return False
        if status in (401, 402, 403, 422):
            return False
        if status == 429:
            rate_markers = (
                "rate_limit", "rate limit", "too_many_requests",
                "too many requests", "quota", "credits exhausted",
                "daily limit", "requests per minute", "tokens per minute",
            )
            return any(marker in detail for marker in rate_markers)
        if status in (408, 425, 500, 502, 503, 504):
            return True
        return any(term in detail for term in (
            "connection failed", "timed out", "timeout",
            "temporarily unavailable", "remote end closed connection",
        ))

    def select(self):
        failures = []
        probe = [
            {"role": "system", "content": "Reply with exactly READY."},
            {"role": "user", "content": "Provider readiness check."},
        ]
        for provider_index, provider in enumerate(self.providers):
            name = provider["name"]
            attempt = {"provider": name, "model": provider["model"], "preflight": "started"}
            self.attempts.append(attempt)
            try:
                response = provider["adapter"](probe)
                if not isinstance(response, str) or not response.strip():
                    raise RuntimeError("Provider readiness check returned an empty response")
            except (RuntimeError, OSError, ValueError) as exc:
                attempt["preflight"] = "failed"
                attempt["error"] = str(exc)
                if not self._is_transient(exc):
                    raise RuntimeError(
                        "Answerability provider %s failed preflight permanently: %s"
                        % (name, exc)
                    ) from exc
                failures.append("%s: %s" % (name, exc))
                continue
            attempt["preflight"] = "passed"
            self.selected = provider
            self.selected_index = provider_index
            return provider
        raise RuntimeError(
            "No answerability provider passed run-level preflight: "
            + " | ".join(failures)
        )

    def metrics(self):
        return {"preflight_attempts": self.attempts, "selected_provider": self.selected.get("name") if self.selected else None, "selected_model": self.selected.get("model") if self.selected else None, "fallback_used": self.selected_index not in (None, 0), "selected_provider_index": self.selected_index}


class PinnedProviderChatAdapter:
    """Pin all benchmark requests to one preflight-approved provider."""

    def __init__(self, provider):
        self.provider_name = provider["name"]
        self.model_name = provider["model"]
        self.adapter = provider["adapter"]
        self.request_count = 0
        self.failed_request_count = 0

    def __call__(self, messages):
        self.request_count += 1
        try:
            return self.adapter(messages)
        except Exception:
            self.failed_request_count += 1
            # No provider switch is permitted after evaluation has begun.
            raise

    def metrics(self):
        return {
            "provider_used": self.provider_name,
            "model_used": self.model_name,
            "evaluation_requests": self.request_count,
            "failed_evaluation_requests": self.failed_request_count,
            "fallback_during_evaluation": False,
        }


def build_answerability_provider_selector(args):
    """Build the ordered preflight chain: Groq -> Cerebras -> SambaNova -> OpenRouter."""
    configs = [
        (
            "groq",
            os.environ.get("SENTIENCE_GROQ_API_KEY"),
            "https://api.groq.com/openai/v1",
            os.environ.get("SENTIENCE_GROQ_MODEL", "openai/gpt-oss-120b"),
        ),
        (
            "cerebras",
            os.environ.get("SENTIENCE_CEREBRAS_API_KEY"),
            "https://api.cerebras.ai/v1",
            os.environ.get("SENTIENCE_CEREBRAS_MODEL", "gpt-oss-120b"),
        ),
        (
            "sambanova",
            os.environ.get("SENTIENCE_SAMBANOVA_API_KEY"),
            "https://api.sambanova.ai/v1",
            os.environ.get("SENTIENCE_SAMBANOVA_MODEL", "GLM-5.3"),
        ),
    ]
    required_chain = os.environ.get("SENTIENCE_REQUIRE_PROVIDER_CHAIN") == "1"
    missing = [
        name for name, key in (
            ("SENTIENCE_GROQ_API_KEY", os.environ.get("SENTIENCE_GROQ_API_KEY")),
            ("SENTIENCE_CEREBRAS_API_KEY", os.environ.get("SENTIENCE_CEREBRAS_API_KEY")),
            ("SENTIENCE_SAMBANOVA_API_KEY", os.environ.get("SENTIENCE_SAMBANOVA_API_KEY")),
        )
        if not key
    ]
    if required_chain and missing:
        raise RuntimeError(
            "Required answerability provider secrets are missing: " + ", ".join(missing)
        )
    if args.answerability_api_key and args.answerability_base_url and args.answerability_model:
        configs.append((
            "openrouter", args.answerability_api_key,
            args.answerability_base_url, args.answerability_model
        ))

    providers = []
    for name, api_key, base_url, model in configs:
        if not api_key:
            continue
        providers.append({
            "name": name,
            "model": model,
            "adapter": OpenAICompatibleChatAdapter(
                base_url=base_url,
                model=model,
                api_key=api_key,
                min_request_interval_seconds=4.5,
            ),
        })
    return RunLevelProviderSelector(providers) if providers else None


def write_answerability_csv(path, rows):
    import csv
    fields = [
        "query_id", "query", "expected_id", "retrieved_ids", "accepted",
        "provider_used", "model_used",
    ]
    with Path(path).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                **row,
                "retrieved_ids": json.dumps(row.get("retrieved_ids", []), ensure_ascii=False),
            })


def rss_mb() -> float:
    # Linux reports ru_maxrss in KiB.
    return float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) / 1024.0


def baseline_recall(brain: UniversalAgentBrain, query: str):
    """Reproduce the pre-change lexical ranking: no threshold or deduplication."""
    import re
    legacy_tokens = lambda value: set(re.findall(r"[\w-]{2,}", value.lower(), flags=re.UNICODE))
    terms = legacy_tokens(query)
    if not terms:
        return []
    now = time.time()
    candidates = []

    def score(payload, confidence, updated_at):
        coverage = len(terms & legacy_tokens(payload)) / len(terms)
        if coverage <= 0:
            return 0.0
        age_days = max(0.0, now - float(updated_at or now)) / 86400.0
        recency = 0.85 + 0.15 * math.exp(-age_days / 30.0)
        certainty = 0.5 + 0.5 * max(0.0, min(1.0, float(confidence)))
        return coverage * recency * certainty

    for node in brain.memory.knowledge_nodes.values():
        payload = json.dumps(node.properties, ensure_ascii=False, sort_keys=True, default=str)
        value = score(node.node_id + " " + node.node_type + " " + payload,
                      node.confidence, node.updated_at)
        if value:
            candidates.append((value, node.updated_at, {"kind": "knowledge", "id": node.node_id}))
    for event in brain.memory.episodic_memory:
        payload = json.dumps(event, ensure_ascii=False, sort_keys=True, default=str)
        evidence = event.get("evidence", {})
        confidence = evidence.get("confidence", 0.5) if isinstance(evidence, dict) else 0.5
        recorded_at = event.get("recorded_at", now)
        value = score(payload, confidence, recorded_at)
        if value:
            candidates.append((value, recorded_at, {"kind": "episode", "id": event.get("event_id")}))
    candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in candidates[:brain.recall_limit]]


def evaluate(brain, queries, recall_fn, diagnostics=None, query_results=None, provider_metadata=None):
    latencies = []
    expected_count = 0
    recalled = 0
    negative_count = 0
    negative_false_positives = 0
    retrieved_total = 0
    incorrect_total = 0
    for query_index, (query, expected_id) in enumerate(queries):
        start = time.perf_counter()
        query_diagnostics = []
        hits = (recall_fn(brain, query, query_diagnostics)
                if diagnostics is not None else recall_fn(brain, query))
        latencies.append((time.perf_counter() - start) * 1000.0)
        if diagnostics is not None:
            diagnostics.append({
                "query": query,
                "expected_id": expected_id,
                "candidate_scores": query_diagnostics,
            })
        ids = [hit.get("id") for hit in hits]
        if query_results is not None:
            query_results.append({
                "query_id": query_index + 1,
                "query": query,
                "expected_id": expected_id or "",
                "retrieved_ids": ids,
                "accepted": bool(expected_id is not None and expected_id in ids),
                "provider_used": (provider_metadata or {}).get("provider_used", ""),
                "model_used": (provider_metadata or {}).get("model_used", ""),
            })
        retrieved_total += len(ids)
        if expected_id is None:
            negative_count += 1
            if ids:
                negative_false_positives += 1
        else:
            expected_count += 1
            if expected_id in ids:
                recalled += 1
            incorrect_total += sum(1 for item in ids if item != expected_id)
    return {
        "queries": len(queries),
        "answerable_queries": expected_count,
        "recall_at_5": recalled / expected_count if expected_count else 0.0,
        "unanswerable_queries": negative_count,
        "false_positive_rate_on_unanswerable": (
            negative_false_positives / negative_count if negative_count else 0.0
        ),
        "irrelevant_result_fraction_on_answerable": (
            incorrect_total / retrieved_total if retrieved_total else 0.0
        ),
        "mean_latency_ms": (sum(latencies) / len(latencies)) if latencies else 0.0,
        "p95_latency_ms": sorted(latencies)[min(
            len(latencies) - 1, math.ceil(0.95 * len(latencies)) - 1
        )] if latencies else 0.0,
        "total_retrieved_candidates": retrieved_total,
    }


def select_answerability_diagnostic_queries(queries):
    """Select a bounded, deterministic live-verifier sample for free-tier APIs.

    Keep one answerable query for every fact, add a second variant for the first
    ten facts, and include ten unanswerable queries: 40 model calls total.
    Candidate-ranking diagnostics still run on the complete 100-query set.
    """
    answerable = {}
    unanswerable = []
    for query, expected_id in queries:
        if expected_id is None:
            unanswerable.append((query, expected_id))
        else:
            answerable.setdefault(expected_id, []).append((query, expected_id))

    selected = [variants[0] for variants in answerable.values() if variants]
    for variants in list(answerable.values())[:10]:
        if len(variants) > 1:
            selected.append(variants[1])
    selected.extend(unanswerable[:10])

    if len(selected) > 40:
        raise ValueError("answerability diagnostic sample exceeds the 40-request budget")
    if not answerable or not unanswerable:
        raise ValueError("answerability diagnostic sample requires positive and negative queries")
    return selected

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="semantic-memory-holdout.json")
    parser.add_argument("--model", default="intfloat/multilingual-e5-small")
    parser.add_argument(
        "--answerability-base-url",
        default=os.environ.get("SENTIENCE_ANSWERABILITY_BASE_URL"),
    )
    parser.add_argument(
        "--answerability-model",
        default=os.environ.get("SENTIENCE_ANSWERABILITY_MODEL"),
    )
    parser.add_argument(
        "--answerability-api-key",
        default=os.environ.get("SENTIENCE_ANSWERABILITY_API_KEY"),
    )
    args = parser.parse_args()
    if bool(args.answerability_base_url) != bool(args.answerability_model):
        parser.error(
            "configure both --answerability-base-url and --answerability-model "
            "(or their SENTIENCE_ANSWERABILITY_* environment variables)"
        )

    queries = []
    for fact_id, statement, variants in FACTS:
        queries.extend((variant, fact_id) for variant in variants)
    queries.extend((query, None) for query in NEGATIVE_QUERIES)
    assert len(queries) == 100, "Holdout must contain exactly 100 questions."

    brain = UniversalAgentBrain(model=lambda messages: "")
    for fact_id, statement, _ in FACTS:
        brain.memory.observe(
            fact_id, {"statement": statement}, source="user_input",
            evidence_level="user_reported", confidence=0.95, node_type="UserFact",
        )

    # Baseline and candidate use identical facts and query order.
    baseline_rss = rss_mb()
    baseline = evaluate(brain, queries, lambda agent, q: baseline_recall(agent, q))

    model_load_start = time.perf_counter()
    provider = MultilingualE5Small(model_name=args.model)
    # Force real model download/load before measuring retrieval latency.
    provider.embed_query("independent multilingual retrieval benchmark")
    embedding_load_seconds = time.perf_counter() - model_load_start
    model_loaded_rss = rss_mb()

    reranker_load_start = time.perf_counter()
    reranker = MultilingualMMARCOCrossEncoder()
    # Warm the verifier before measuring per-query retrieval latency.
    reranker("What is the project name?", "The project is named SENTIENCE.")
    reranker_load_seconds = time.perf_counter() - reranker_load_start
    reranker_loaded_rss = rss_mb()

    brain.embedding_fn = provider
    brain.reranker_fn = reranker
    brain.reranker_threshold = 0.0
    brain._retrieval_warning = None

    # Run candidate ranking on the full diagnostic set without consuming any
    # host-LLM requests. The verifier is evaluated separately on a bounded sample.
    brain.answerability_fn = None
    candidate_score_diagnostics = []
    semantic = evaluate(
        brain, queries,
        lambda agent, q, details: agent._recall(q, diagnostics=details),
        diagnostics=candidate_score_diagnostics,
    )

    answerability_verifier = None
    answerability_semantic = None
    answerability_score_diagnostics = []
    answerability_queries = []
    provider_selector = build_answerability_provider_selector(args)
    pinned_provider = None
    answerability_query_results = []
    answerability_csv_path = str(Path(args.output).with_suffix(".csv"))
    if provider_selector is not None:
        selected_provider = provider_selector.select()
        pinned_provider = PinnedProviderChatAdapter(selected_provider)
        answerability_verifier = build_semantic_answerability_policy(pinned_provider)
        answerability_queries = select_answerability_diagnostic_queries(queries)
        brain.answerability_fn = answerability_verifier
        try:
            answerability_semantic = evaluate(
                brain, answerability_queries,
                lambda agent, q, details: agent._recall(q, diagnostics=details),
                diagnostics=answerability_score_diagnostics,
                query_results=answerability_query_results,
                provider_metadata={
                    "provider_used": pinned_provider.provider_name,
                    "model_used": pinned_provider.model_name,
                },
            )
        except Exception:
            write_answerability_csv(answerability_csv_path, answerability_query_results)
            raise
        write_answerability_csv(answerability_csv_path, answerability_query_results)
    final_rss = rss_mb()
    semantic_gate_passed = is_semantic_answerability_gate_passed(
        {
            "accepted_answer_recall_at_5": answerability_semantic["recall_at_5"],
            "false_positive_rate_on_unanswerable": (
                answerability_semantic["false_positive_rate_on_unanswerable"]
            ),
        } if answerability_semantic is not None else None,
        verifier_configured=answerability_verifier is not None,
    )

    # Measure ranking independently from the current answerability/acceptance gate.
    # Cross-encoder outputs are raw ranking scores, not calibrated probabilities.
    answerable_diagnostics = [
        item for item in candidate_score_diagnostics
        if item.get("expected_id") is not None
    ]
    ranking_hits = 0
    top1_hits = 0
    ranking_count = 0
    for item in answerable_diagnostics:
        expected_id = item["expected_id"]
        scored = [
            score for score in item.get("candidate_scores", [])
            if score.get("reranker_score") is not None
        ]
        scored.sort(key=lambda score: float(score["reranker_score"]), reverse=True)
        ranked_ids = [score.get("id") for score in scored]
        ranking_count += 1
        if expected_id in ranked_ids[:5]:
            ranking_hits += 1
        if ranked_ids and ranked_ids[0] == expected_id:
            top1_hits += 1
    ranking_metrics = {
        "answerable_queries": ranking_count,
        "candidate_recall_at_5": ranking_hits / ranking_count if ranking_count else 0.0,
        "top1_accuracy": top1_hits / ranking_count if ranking_count else 0.0,
        "score_semantics": "raw cross-encoder ranking logits; not calibrated probabilities",
    }

    report = {
        "benchmark": "multilingual semantic-memory diagnostic (previously inspected; not a blind holdout)",
        "model": args.model,
        "question_count": len(queries),
        "fact_count": len(FACTS),
        "languages": ["Arabic", "English", "Arabic-English mixed"],
        "baseline_pre_change_lexical": baseline,
        "candidate_hybrid_semantic": semantic,
        "candidate_ranking_metrics": ranking_metrics,
        "retrieval_acceptance_metrics": {
            "threshold_filtered_recall_at_5": semantic["recall_at_5"],
            "raw_threshold_false_positive_rate_on_unanswerable": semantic["false_positive_rate_on_unanswerable"],
        },
        "semantic_answerability_metrics": (
            {
                "accepted_answer_recall_at_5": answerability_semantic["recall_at_5"],
                "false_positive_rate_on_unanswerable": (
                    answerability_semantic["false_positive_rate_on_unanswerable"]
                ),
            }
            if answerability_semantic is not None else None
        ),
        "answerability_evaluation_sample": {
            "question_count": len(answerability_queries),
            "answerable_queries": sum(1 for _, expected in answerability_queries if expected is not None),
            "unanswerable_queries": sum(1 for _, expected in answerability_queries if expected is None),
            "maximum_live_model_requests": 40,
            "selection": "one query per fact, a second variant for ten facts, and ten unanswerable queries",
            "note": "bounded diagnostic sample only; not a blind release holdout",
        } if answerability_verifier is not None else None,
        "answerability_evidence_eligibility": {
            # evaluate() stores per-query diagnostics with candidate details
            # nested under "candidate_scores"; aggregate those records rather
            # than looking for candidate-level fields on the query wrapper.
            "candidate_count": sum(
                len(item.get("candidate_scores", []))
                for item in answerability_score_diagnostics
            ),
            "eligible_count": sum(
                1 for item in answerability_score_diagnostics
                for candidate in item.get("candidate_scores", [])
                if candidate.get("answerability_evidence_eligible") is True
            ),
            "ineligible_count": sum(
                1 for item in answerability_score_diagnostics
                for candidate in item.get("candidate_scores", [])
                if candidate.get("answerability_evidence_eligible") is False
            ),
            "eligible_source_sets": sorted({
                tuple(candidate.get("answerability_evidence_sources", []))
                for item in answerability_score_diagnostics
                for candidate in item.get("candidate_scores", [])
                if candidate.get("answerability_evidence_eligible") is True
            }),
        },
        "retrieval_warning": brain._retrieval_warning,
        "answerability_policy_configured": brain.answerability_fn is not None,
        "answerability_verifier_model": pinned_provider.model_name if pinned_provider is not None else None,
        "answerability_provider_used": pinned_provider.provider_name if pinned_provider is not None else None,
        "answerability_provider_model": pinned_provider.model_name if pinned_provider is not None else None,
        "answerability_provider_preflight": provider_selector.metrics() if provider_selector is not None else {},
        "answerability_provider_metrics": pinned_provider.metrics() if pinned_provider is not None else {},
        "live_eval_status": ("DEGRADED" if provider_selector is not None and provider_selector.selected_index not in (None, 0) else ("PASS" if pinned_provider is not None and answerability_semantic is not None else "FAIL")),
        "live_eval_status_reason": ("run-level preflight selected a fallback provider; keep provider/model reports separate" if provider_selector is not None and provider_selector.selected_index not in (None, 0) else ("single pinned provider completed the configured evaluation" if pinned_provider is not None and answerability_semantic is not None else "no successful pinned-provider evaluation was completed")),
        "answerability_csv": answerability_csv_path if pinned_provider is not None else None,
        "decision_layer_measured": (
            "host_llm_semantic_verifier_with_evidence_quote"
            if brain.answerability_fn is not None
            else "cross_encoder_raw_logit_threshold_only"
        ),
        "answerability_calibration_claim": False,
        "candidate_score_diagnostics": candidate_score_diagnostics,
        "answerability_score_diagnostics": answerability_score_diagnostics,
        "embedding_model": args.model,
        "reranker_model": reranker.model_name,
        "embedding_model_load_seconds": embedding_load_seconds,
        "reranker_model_load_seconds": reranker_load_seconds,
        "total_model_load_seconds": embedding_load_seconds + reranker_load_seconds,
        "rss_mb_before_model": baseline_rss,
        "rss_mb_after_embedding_load": model_loaded_rss,
        "rss_mb_after_reranker_load": reranker_loaded_rss,
        "rss_mb_after_evaluation": final_rss,
        "embedding_model_rss_delta_mb": max(0.0, model_loaded_rss - baseline_rss),
        "reranker_model_rss_delta_mb": max(0.0, reranker_loaded_rss - model_loaded_rss),
        "evaluation_rss_delta_mb": max(0.0, final_rss - reranker_loaded_rss),
        "acceptance": {
            "minimum_candidate_recall_at_5": 0.90,
            "maximum_raw_threshold_false_positive_rate_on_unanswerable": 0.10,
            "required_candidate_recall_improvement_over_baseline": True,
        },
        "gate_scope": (
            "candidate ranking and diagnostic answerability; "
            + (
                "host LLM verifier was configured on a bounded 40-request diagnostic sample; "
                "the dataset is previously inspected and is not a blind release holdout"
                if answerability_verifier is not None
                else "no semantic answerability verifier configured"
            )
        ),
        "passed": (
            ranking_metrics["candidate_recall_at_5"] >= 0.90
            and semantic["false_positive_rate_on_unanswerable"] <= 0.10
            and ranking_metrics["candidate_recall_at_5"] > baseline["recall_at_5"]
            and semantic_gate_passed
        ),
        "semantic_answerability_gate_passed": semantic_gate_passed,
        "release_gate_passed": False,
        "query_manifest": [
            {"query": query, "expected_id": expected}
            for query, expected in queries
        ],
    }
    Path(args.output).write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
