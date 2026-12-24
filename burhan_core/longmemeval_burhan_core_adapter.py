"""Official-schema LongMemEval adapter and offline evaluator for `burhan_core.BurhanKernel`.

Supports the real LongMemEval JSON files (`longmemeval_oracle.json`,
`longmemeval_s_cleaned.json`, `longmemeval_m_cleaned.json`) WITHOUT paid API calls,
network access, or fabricated scores.

Usage:
  # Run built-in 5-category schema smoke test (NOT an official benchmark score):
  python3 longmemeval_burhan_core_adapter.py --smoke-test

  # Evaluate on a downloaded official LongMemEval JSON file:
  python3 longmemeval_burhan_core_adapter.py --dataset /path/to/longmemeval_oracle.json --out report.json
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import math
from pathlib import Path
import re
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from burhan_core import BurhanKernel, EpistemicState


_TOKEN_RE = re.compile(r"[\w\u0600-\u06FF-]+", flags=re.UNICODE)
_STOPWORDS = frozenset({
    "the", "a", "an", "of", "to", "in", "on", "for", "and", "or", "is", "are",
    "was", "were", "what", "which", "who", "when", "where", "how", "did", "do",
    "does", "i", "my", "me", "you", "your", "it", "this", "that", "at", "by",
    "from", "with", "as", "be", "have", "has", "had", "been",
})


def _tokenize(text: str) -> List[str]:
    return [t for t in _TOKEN_RE.findall((text or "").casefold()) if t not in _STOPWORDS]


def _parse_session_ts(raw_date: Optional[str], fallback_idx: int) -> float:
    """Parse LongMemEval session dates (e.g. '2023/05/20 (Sat) 02:21') deterministically."""
    if raw_date:
        cleaned = re.sub(r"\([^)]*\)", "", str(raw_date)).strip()
        for fmt in ("%Y/%m/%d %H:%M", "%Y-%m-%d %H:%M", "%Y/%m/%d", "%Y-%m-%d"):
            try:
                return datetime.strptime(cleaned, fmt).timestamp()
            except ValueError:
                continue
    return float(fallback_idx + 1)


def _extract_slot_candidates(text: str) -> List[Tuple[str, str]]:
    """Lightweight deterministic key/value extraction for knowledge-update turns.

    Returns conservative (slot, value) pairs only when explicit update markers exist.
    Never invents facts; ambiguous turns stay stored as raw episodic evidence.
    """
    pairs: List[Tuple[str, str]] = []
    # Pattern: "my <slot> is now <val>" / "I moved to <val>" / "switched to <val>"
    m_now = re.search(
        r"\bmy\s+([a-z][a-z0-9_\s]{1,28}?)\s+(?:is\s+now|changed\s+to|updated\s+to)\s+([^.;,!?]{1,64})",
        text,
        flags=re.IGNORECASE,
    )
    if m_now:
        slot = re.sub(r"\s+", "_", m_now.group(1).strip().casefold())
        pairs.append((slot, m_now.group(2).strip()))

    m_move = re.search(
        r"\bi\s+(?:just\s+)?(?:moved|relocated)\s+to\s+([^.;,!?]{1,48})",
        text,
        flags=re.IGNORECASE,
    )
    if m_move:
        pairs.append(("location", m_move.group(1).strip()))

    m_job = re.search(
        r"\bi\s+(?:started\s+working\s+as|am\s+now\s+(?:a|an)|switched\s+jobs\s+to)\s+([^.;,!?]{1,64})",
        text,
        flags=re.IGNORECASE,
    )
    if m_job:
        pairs.append(("job", m_job.group(1).strip()))
    return pairs


def _extract_correction_flag(text: str) -> bool:
    return bool(re.search(r"\b(now|moved|relocated|changed|updated|switched|actually|no longer|correction)\b", text, flags=re.I))


def _bm25_rank(
    query: str,
    turns: Sequence[Dict[str, Any]],
    *,
    top_k: int = 5,
) -> List[Tuple[float, Dict[str, Any]]]:
    q_tokens = set(_tokenize(query))
    if not q_tokens or not turns:
        return []
    docs = [(t, _tokenize(t["content"])) for t in turns]
    n = len(docs)
    avgdl = sum(len(toks) for _, toks in docs) / max(1, n)
    df: Dict[str, int] = {}
    for term in q_tokens:
        df[term] = sum(1 for _, toks in docs if term in toks)

    k1, b = 1.2, 0.75
    scored: List[Tuple[float, Dict[str, Any]]] = []
    for turn, toks in docs:
        if not toks:
            continue
        tf: Dict[str, int] = {}
        for tok in toks:
            if tok in q_tokens:
                tf[tok] = tf.get(tok, 0) + 1
        if not tf:
            continue
        score = 0.0
        dl = len(toks)
        for term, freq in tf.items():
            idf = math.log(1.0 + (n - df[term] + 0.5) / (df[term] + 0.5))
            denom = freq + k1 * (1.0 - b + b * dl / max(1.0, avgdl))
            score += idf * (freq * (k1 + 1.0)) / max(1e-9, denom)
        scored.append((score, turn))
    scored.sort(key=lambda item: (item[0], item[1]["session_ts"], item[1]["turn_idx"]), reverse=True)
    return scored[:top_k]


class BurhanLongMemEvalAdapter:
    """Deterministic, zero-LLM retrieval & epistemic gate over `BurhanKernel`."""

    def __init__(self, *, abstain_threshold: float = 0.25) -> None:
        self.abstain_threshold = float(abstain_threshold)

    def evaluate_item(self, item: Dict[str, Any]) -> Dict[str, Any]:
        kernel = BurhanKernel()
        sessions = item.get("haystack_sessions") or []
        dates = item.get("haystack_dates") or []
        session_ids = item.get("haystack_session_ids") or [f"s{i}" for i in range(len(sessions))]
        indexed_turns: List[Dict[str, Any]] = []

        for s_idx, session in enumerate(sessions):
            s_id = str(session_ids[s_idx]) if s_idx < len(session_ids) else f"s{s_idx}"
            s_date = dates[s_idx] if s_idx < len(dates) else None
            s_ts = _parse_session_ts(s_date, s_idx)
            for t_idx, turn in enumerate(session):
                role = str(turn.get("role", "user"))
                content = str(turn.get("content", "")).strip()
                if not content:
                    continue
                turn_ts = s_ts + (t_idx * 0.001)
                indexed_turns.append({
                    "session_id": s_id,
                    "session_date": s_date,
                    "session_ts": turn_ts,
                    "turn_idx": t_idx,
                    "role": role,
                    "content": content,
                })
                # Store user statements as bitemporal episodic records inside BurhanKernel.
                if role == "user":
                    for slot, val in _extract_slot_candidates(content):
                        confirmed = _extract_correction_flag(content) or kernel.query_fact("user", slot)["history_count"] == 0
                        kernel.record_fact(
                            entity="user",
                            slot=slot,
                            value=val,
                            valid_from=turn_ts,
                            source_id=f"{s_id}:{t_idx}",
                            confirmed=confirmed,
                            idempotency_key=f"{item.get('question_id', 'q')}:{s_id}:{t_idx}:{slot}",
                        )

        question = str(item.get("question", ""))
        ranked = _bm25_rank(question, [t for t in indexed_turns if t["role"] == "user"], top_k=5)
        if not ranked:
            ranked = _bm25_rank(question, indexed_turns, top_k=5)

        top_score = ranked[0][0] if ranked else 0.0
        q_lower = question.casefold()

        # Check structured bitemporal slots FIRST for knowledge-update queries
        # (slot queries work even when question wording differs from the update turn).
        for slot_name, keywords in (
            ("location", ("live", "living", "moved", "city", "location", "where am i")),
            ("job", ("job", "work", "working", "role", "profession")),
        ):
            if any(kw in q_lower for kw in keywords):
                fact = kernel.query_fact("user", slot_name)
                if fact["state"] == EpistemicState.SUPPORTED.value and fact["value"] is not None:
                    src_sid = str(fact.get("source_id", "")).split(":")[0]
                    # Also resolve latest matching session_id from kernel history if needed
                    ret_sids = [t["session_id"] for _, t in ranked]
                    if not ret_sids and indexed_turns:
                        ret_sids = [
                            t["session_id"] for t in reversed(indexed_turns)
                            if t["role"] == "user" and str(fact["value"]).casefold() in t["content"].casefold()
                        ][:1]
                    return {
                        "question_id": item.get("question_id"),
                        "question_type": item.get("question_type"),
                        "epistemic_state": fact["state"],
                        "abstained": False,
                        "predicted_answer": str(fact["value"]),
                        "retrieved_session_ids": ret_sids,
                        "top_score": round(top_score, 4),
                        "kernel_integrity_ok": kernel.verify_integrity(),
                        "kernel_events": kernel.event_count,
                    }
                if fact["state"] == EpistemicState.CONTRADICTED.value:
                    return {
                        "question_id": item.get("question_id"),
                        "question_type": item.get("question_type"),
                        "epistemic_state": EpistemicState.CONTRADICTED.value,
                        "abstained": True,
                        "predicted_answer": "Conflicting unconfirmed evidence exists for that fact.",
                        "retrieved_session_ids": [t["session_id"] for _, t in ranked],
                        "top_score": round(top_score, 4),
                        "kernel_integrity_ok": kernel.verify_integrity(),
                        "kernel_events": kernel.event_count,
                    }

        # Abstain explicitly when retrieval evidence is too weak (never hallucinate).
        if not ranked or top_score < self.abstain_threshold:
            return {
                "question_id": item.get("question_id"),
                "question_type": item.get("question_type"),
                "epistemic_state": EpistemicState.UNKNOWN.value,
                "abstained": True,
                "predicted_answer": "I don't have enough evidence from our prior conversations to answer that.",
                "retrieved_session_ids": [],
                "top_score": round(top_score, 4),
                "kernel_integrity_ok": kernel.verify_integrity(),
                "kernel_events": kernel.event_count,
            }

        # Otherwise return the highest-scoring evidence turn (temporal/single/multi-session recall).
        best_turn = ranked[0][1]
        return {
            "question_id": item.get("question_id"),
            "question_type": item.get("question_type"),
            "epistemic_state": EpistemicState.METADATA_ELIGIBLE.value,
            "abstained": False,
            "predicted_answer": best_turn["content"],
            "retrieved_session_ids": [t["session_id"] for _, t in ranked],
            "top_score": round(top_score, 4),
            "kernel_integrity_ok": kernel.verify_integrity(),
            "kernel_events": kernel.event_count,
        }


def _answer_hit(pred: str, gold: str, *, is_abstention: bool, abstained: bool) -> bool:
    if is_abstention:
        return abstained
    if not gold:
        return False
    return gold.casefold().strip() in (pred or "").casefold()


def run_dataset(items: Sequence[Dict[str, Any]], *, abstain_threshold: float = 0.25) -> Dict[str, Any]:
    adapter = BurhanLongMemEvalAdapter(abstain_threshold=abstain_threshold)
    t0 = time.perf_counter()
    per_type: Dict[str, Dict[str, int]] = {}
    predictions: List[Dict[str, Any]] = []
    answer_hits = 0
    retrieval_hits = 0
    retrieval_total = 0
    integrity_ok_count = 0

    for item in items:
        res = adapter.evaluate_item(item)
        qtype = str(item.get("question_type", "unknown"))
        is_abs = qtype.endswith("_abs") or bool(item.get("is_abstention"))
        gold_answer = str(item.get("answer", ""))
        gold_sessions = {str(s) for s in (item.get("answer_session_ids") or [])}

        hit = _answer_hit(res["predicted_answer"], gold_answer, is_abstention=is_abs, abstained=res["abstained"])
        ret_hit = None
        if gold_sessions:
            retrieval_total += 1
            ret_hit = bool(gold_sessions & set(res["retrieved_session_ids"]))
            retrieval_hits += int(ret_hit)

        answer_hits += int(hit)
        integrity_ok_count += int(res["kernel_integrity_ok"])

        bucket = per_type.setdefault(qtype, {"total": 0, "answer_hits": 0, "abstained": 0})
        bucket["total"] += 1
        bucket["answer_hits"] += int(hit)
        bucket["abstained"] += int(res["abstained"])

        predictions.append({**res, "answer_hit": hit, "retrieval_hit_at_5": ret_hit})

    elapsed = time.perf_counter() - t0
    n = max(1, len(items))
    return {
        "total_items": len(items),
        "answer_substring_or_abstain_hit_rate": round(answer_hits / n, 4),
        "retrieval_hit_at_5": round(retrieval_hits / retrieval_total, 4) if retrieval_total else None,
        "kernel_integrity_pass_rate": round(integrity_ok_count / n, 4),
        "elapsed_sec": round(elapsed, 4),
        "per_question_type": per_type,
        "note": (
            "Offline deterministic adapter (no LLM judge). For official LongMemEval leaderboard "
            "comparability, score predictions JSON with LongMemEval's official judge script."
        ),
        "predictions": predictions,
    }


def _smoke_dataset() -> List[Dict[str, Any]]:
    """Minimal 5-item synthetic schema smoke test (NOT an official LongMemEval score)."""
    return [
        {
            "question_id": "smoke-extract-1",
            "question_type": "single-session-user",
            "question": "What color is my bicycle?",
            "answer": "dark green",
            "haystack_session_ids": ["s1", "s2"],
            "haystack_dates": ["2025/01/10 (Fri) 10:00", "2025/01/11 (Sat) 12:00"],
            "answer_session_ids": ["s1"],
            "haystack_sessions": [
                [{"role": "user", "content": "I bought a dark green bicycle yesterday."}],
                [{"role": "user", "content": "The weather was sunny today."}],
            ],
        },
        {
            "question_id": "smoke-update-1",
            "question_type": "knowledge-update",
            "question": "Where am I living now?",
            "answer": "Amman",
            "haystack_session_ids": ["s1", "s2"],
            "haystack_dates": ["2025/01/05 (Sun) 09:00", "2025/02/01 (Sat) 18:00"],
            "answer_session_ids": ["s2"],
            "haystack_sessions": [
                [{"role": "user", "content": "I moved to Irbid last year."}],
                [{"role": "user", "content": "Quick update: I moved to Amman this week."}],
            ],
        },
        {
            "question_id": "smoke-job-update-1",
            "question_type": "knowledge-update",
            "question": "What is my current job?",
            "answer": "systems engineer",
            "haystack_session_ids": ["s1", "s2"],
            "haystack_dates": ["2025/01/01 (Wed) 08:00", "2025/03/01 (Sat) 09:00"],
            "answer_session_ids": ["s2"],
            "haystack_sessions": [
                [{"role": "user", "content": "I started working as a junior analyst."}],
                [{"role": "user", "content": "I am now a systems engineer."}],
            ],
        },
        {
            "question_id": "smoke-multi-1",
            "question_type": "multi-session",
            "question": "Which café did I mention meeting Sami at?",
            "answer": "Rumi Cafe",
            "haystack_session_ids": ["s1", "s2"],
            "haystack_dates": ["2025/02/10 (Mon) 15:00", "2025/02/12 (Wed) 16:00"],
            "answer_session_ids": ["s2"],
            "haystack_sessions": [
                [{"role": "user", "content": "I need to review my notes tomorrow."}],
                [{"role": "user", "content": "I am meeting Sami at Rumi Cafe on Friday."}],
            ],
        },
        {
            "question_id": "smoke-abs-1",
            "question_type": "single-session-user_abs",
            "question": "What is my passport number?",
            "answer": "",
            "is_abstention": True,
            "haystack_session_ids": ["s1"],
            "haystack_dates": ["2025/01/02 (Thu) 11:00"],
            "answer_session_ids": [],
            "haystack_sessions": [
                [{"role": "user", "content": "I cooked lentils for dinner tonight."}],
            ],
        },
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="Offline LongMemEval adapter for burhan_core.BurhanKernel")
    parser.add_argument("--smoke-test", action="store_true", help="Run 5-item synthetic schema smoke test")
    parser.add_argument("--dataset", type=str, help="Path to official LongMemEval JSON file")
    parser.add_argument("--out", type=str, help="Optional output path for JSON report")
    parser.add_argument("--abstain-threshold", type=float, default=0.25)
    args = parser.parse_args()

    if args.smoke_test:
        items = _smoke_dataset()
    elif args.dataset:
        items = json.loads(Path(args.dataset).read_text(encoding="utf-8"))
    else:
        parser.error("Provide either --smoke-test or --dataset /path/to/longmemeval_*.json")

    report = run_dataset(items, abstain_threshold=args.abstain_threshold)
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    summary = {k: v for k, v in report.items() if k != "predictions"}
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()