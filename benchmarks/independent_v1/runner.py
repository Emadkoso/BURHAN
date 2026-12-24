"""Independent, deterministic memory-mechanism benchmark.

Run:
  python -m benchmarks.independent_v1.runner --json-out report.json

No model adapter, network, API key, or paid service is used. The benchmark
compares BURHAN's public fact lifecycle against independent implementations.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import sqlite3
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from burhan.fact_lifecycle import FactLifecycleManager
from burhan.tii import TIIEngine

SEED = 20261224
CASES_PER_CATEGORY = 40
CATEGORIES = (
    "explicit_correction",
    "unconfirmed_conflict",
    "sequential_corrections",
    "distractor_retrieval",
)
SYSTEMS = ("burhan_tii", "sqlite_event_store", "raw_transcript", "bm25_recency")


def make_dataset(seed: int = SEED) -> List[Dict[str, Any]]:
    rng = random.Random(seed)
    cases: List[Dict[str, Any]] = []
    for category in CATEGORIES:
        for index in range(CASES_PER_CATEGORY):
            suffix = "%04x" % rng.randrange(65536)
            entity, slot = "entity_" + suffix, "field_" + suffix
            initial = "VALUE_" + suffix + "_A"
            events: List[Dict[str, str]] = [
                {"entity": entity, "slot": slot, "value": initial, "kind": "assertion"}
            ]
            if category == "explicit_correction":
                events.append({"entity": entity, "slot": slot,
                               "value": "VALUE_" + suffix + "_B", "kind": "correction"})
                expected, history, conflict = events[-1]["value"], 1, False
            elif category == "unconfirmed_conflict":
                events.append({"entity": entity, "slot": slot,
                               "value": "VALUE_" + suffix + "_X", "kind": "assertion"})
                expected, history, conflict = initial, 0, True
            elif category == "sequential_corrections":
                for revision in range(1, 4):
                    events.append({"entity": entity, "slot": slot,
                                   "value": "VALUE_" + suffix + "_" + str(revision),
                                   "kind": "correction"})
                expected, history, conflict = events[-1]["value"], 3, False
            else:
                for distractor in range(12):
                    events.append({
                        "entity": "distractor_" + suffix + "_" + str(distractor),
                        "slot": "noise_" + str(distractor),
                        "value": "NOISE_" + suffix + "_" + str(distractor),
                        "kind": "assertion",
                    })
                expected, history, conflict = initial, 0, False
            cases.append({
                "case_id": category + "-" + str(index + 1).zfill(3),
                "category": category, "entity": entity, "slot": slot,
                "query": entity + " " + slot, "events": events,
                "expected": {"value": expected, "history_count": history,
                             "conflict_detected": conflict},
            })
    return cases


def wilson(successes: int, total: int) -> List[float]:
    if total == 0:
        return [0.0, 0.0]
    z = 1.959963984540054
    p = successes / total
    den = 1.0 + z * z / total
    center = (p + z * z / (2.0 * total)) / den
    radius = z * math.sqrt(p * (1.0 - p) / total + z * z / (4.0 * total * total)) / den
    return [round(max(0.0, center - radius), 6),
            round(min(1.0, center + radius), 6)]


class SQLiteEventStore:
    """Independent append-only reference implementation with explicit revisions."""

    def __init__(self, path: str) -> None:
        self.path = path
        self.db = sqlite3.connect(path)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY AUTOINCREMENT, "
            "entity TEXT NOT NULL, slot TEXT NOT NULL, value TEXT NOT NULL, "
            "kind TEXT NOT NULL, status TEXT NOT NULL)"
        )
        self.db.commit()

    def add(self, event: Dict[str, str]) -> str:
        current = self.current(event["entity"], event["slot"])
        if current and current["value"] == event["value"]:
            return "unchanged"
        if current and event["kind"] != "correction":
            return "conflict_unconfirmed"
        if current:
            self.db.execute(
                "UPDATE events SET status='SUPERSEDED' WHERE seq=?",
                (current["seq"],),
            )
        self.db.execute(
            "INSERT INTO events(entity,slot,value,kind,status) VALUES(?,?,?,?,?)",
            (event["entity"], event["slot"], event["value"], event["kind"], "ACTIVE"),
        )
        self.db.commit()
        return "recorded"

    def current(self, entity: str, slot: str) -> Optional[Dict[str, Any]]:
        row = self.db.execute(
            "SELECT seq,value FROM events WHERE entity=? AND slot=? AND status='ACTIVE' "
            "ORDER BY seq DESC LIMIT 1", (entity, slot)
        ).fetchone()
        if row is None:
            return None
        history = self.db.execute(
            "SELECT COUNT(*) FROM events WHERE entity=? AND slot=? AND status='SUPERSEDED'",
            (entity, slot),
        ).fetchone()[0]
        return {"seq": row[0], "value": row[1], "history_count": history}

    def close(self) -> None:
        self.db.close()


def _tokens(value: str) -> set:
    return set(re.findall(r"[\w-]+", value.casefold(), flags=re.UNICODE))


def _run_burhan(case: Dict[str, Any], root: Path) -> Dict[str, Any]:
    path = root / (case["case_id"] + ".tii.json")
    memory = TIIEngine(ticks_per_game_day=86400, persistence_path=str(path))
    manager = FactLifecycleManager(memory)
    statuses = []
    for index, event in enumerate(case["events"]):
        statuses.append(manager.observe_fact(
            event["entity"], event["slot"], event["value"],
            turn_id=case["case_id"] + ":" + str(index),
            source="user_saved_memory", confidence=0.9,
            evidence_level="user_reported", change_type=event["kind"],
        )["status"])
    memory.save()
    del manager, memory
    restored = TIIEngine.load(str(path))
    current = FactLifecycleManager(restored).current(case["entity"], case["slot"])
    return {
        "value": current["value"] if current else None,
        "history_count": len(current.get("history", [])) if current else 0,
        "conflict_detected": "conflict_unconfirmed" in statuses,
        "reload_ok": True,
    }


def _run_sqlite(case: Dict[str, Any], root: Path) -> Dict[str, Any]:
    path = str(root / (case["case_id"] + ".sqlite"))
    store = SQLiteEventStore(path)
    statuses = [store.add(event) for event in case["events"]]
    store.close()
    reopened = SQLiteEventStore(path)
    current = reopened.current(case["entity"], case["slot"])
    reopened.close()
    return {
        "value": current["value"] if current else None,
        "history_count": current["history_count"] if current else 0,
        "conflict_detected": "conflict_unconfirmed" in statuses,
        "reload_ok": True,
    }


def _run_transcript(case: Dict[str, Any]) -> Dict[str, Any]:
    rows = list(case["events"])
    target = [row for row in rows
              if row["entity"] == case["entity"] and row["slot"] == case["slot"]]
    latest = target[-1] if target else None
    return {
        "value": latest["value"] if latest else None,
        "history_count": 0,
        "conflict_detected": False,
        "reload_ok": None,
    }


def _run_bm25(case: Dict[str, Any]) -> Dict[str, Any]:
    rows = list(case["events"])
    query = _tokens(case["query"])
    documents = [
        (index, row, _tokens(row["entity"] + " " + row["slot"] + " " + row["value"]))
        for index, row in enumerate(rows)
    ]
    n = max(1, len(documents))
    df = {term: sum(term in terms for _, _, terms in documents) for term in query}
    ranked: List[Tuple[float, int, Dict[str, str]]] = []
    for index, row, terms in documents:
        score = 0.0
        for term in query & terms:
            idf = math.log(1.0 + (n - df.get(term, 0) + 0.5) / (df.get(term, 0) + 0.5))
            score += idf
        # Recency is an explicit tie-breaker, not hidden in the relevance score.
        ranked.append((score, index, row))
    ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
    selected = ranked[0][2] if ranked and ranked[0][0] > 0 else None
    return {
        "value": selected["value"] if selected else None,
        "history_count": 0,
        "conflict_detected": False,
        "reload_ok": None,
    }


def _score(actual: Dict[str, Any], expected: Dict[str, Any]) -> Dict[str, bool]:
    return {
        "active_value_correct": actual["value"] == expected["value"],
        "history_count_correct": actual["history_count"] == expected["history_count"],
        "conflict_detection_correct": (
            actual["conflict_detected"] == expected["conflict_detected"]
        ),
        "reload_ok": (bool(actual["reload_ok"]) if actual["reload_ok"] is not None else None),
    }


def run_benchmark() -> Dict[str, Any]:
    cases = make_dataset()
    raw: Dict[str, List[Dict[str, Any]]] = {name: [] for name in SYSTEMS}
    with tempfile.TemporaryDirectory(prefix="burhan-independent-v1-") as directory:
        root = Path(directory)
        for case in cases:
            outcomes = {
                "burhan_tii": _run_burhan(case, root),
                "sqlite_event_store": _run_sqlite(case, root),
                "raw_transcript": _run_transcript(case),
                "bm25_recency": _run_bm25(case),
            }
            for system, actual in outcomes.items():
                metrics = _score(actual, case["expected"])
                raw[system].append({
                    "case_id": case["case_id"], "category": case["category"],
                    "actual": actual, "expected": case["expected"], "metrics": metrics,
                })
    summary: Dict[str, Any] = {}
    for system, rows in raw.items():
        summary[system] = {}
        for metric in ("active_value_correct", "history_count_correct",
                       "conflict_detection_correct", "reload_ok"):
            scored = [row for row in rows if row["metrics"][metric] is not None]
            successes = sum(bool(row["metrics"][metric]) for row in scored)
            total = len(scored)
            summary[system][metric] = {
                "successes": successes, "total": total,
                "rate": round(successes / total, 6) if total else None,
                "wilson_95": wilson(successes, total),
            }
        summary[system]["by_category"] = {}
        for category in CATEGORIES:
            subset = [row for row in rows if row["category"] == category]
            summary[system]["by_category"][category] = {
                metric: sum(bool(row["metrics"][metric]) for row in subset)
                for metric in ("active_value_correct", "history_count_correct",
                               "conflict_detection_correct", "reload_ok")
            }
    dataset_bytes = json.dumps(cases, sort_keys=True, ensure_ascii=False,
                               separators=(",", ":")).encode("utf-8")
    report = {
        "benchmark": "burhan_independent_memory_mechanisms_v1",
        "seed": SEED, "case_count": len(cases),
        "cases_per_category": CASES_PER_CATEGORY, "categories": list(CATEGORIES),
        "systems": list(SYSTEMS),
        "dataset_sha256": hashlib.sha256(dataset_bytes).hexdigest(),
        "summary": summary, "case_results": raw,
        "design": {
            "same_event_stream_per_case": True,
            "independent_sqlite_reference": True,
            "burhan_reloaded_from_tii_snapshot": True,
            "sqlite_reopened_before_scoring": True,
            "network_calls": 0, "model_calls": 0, "paid_api_calls": 0,
            "randomized_order": False,
        },
        "limitations": [
            "This is a deterministic memory-mechanism benchmark, not a foundation-model reasoning benchmark.",
            "The dataset is synthetic and generated from a published seed; it is not a hidden external corpus.",
            "SQLiteEventStore is an independent reference implementation, not a commercial product.",
            "BM25 and raw transcript are retrieval baselines; neither is a full agent architecture.",
            "The benchmark does not authenticate source truth; all supplied events are treated as user-reported input.",
            "Passing this suite cannot establish general intelligence, security, or production superiority.",
        ],
    }
    encoded = json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    report["report_sha256"] = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json-out", default="burhan-independent-memory-v1.json")
    args = parser.parse_args()
    report = run_benchmark()
    Path(args.json_out).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "benchmark": report["benchmark"],
        "case_count": report["case_count"],
        "dataset_sha256": report["dataset_sha256"],
        "summary": report["summary"],
        "report_sha256": report["report_sha256"],
        "limitations": report["limitations"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
