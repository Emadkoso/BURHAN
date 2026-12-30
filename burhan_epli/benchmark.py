"""Deterministic, local retrieval/storage comparison harness (no network or model calls)."""
import hashlib
import json
import tempfile
import time
from pathlib import Path

from .engine import EPLIEngine
from .models import SourceDescriptor


def _rank_metrics(ranked, relevant, k=10):
    hits = [i + 1 for i, item in enumerate(ranked[:k]) if item in relevant]
    recall = len(set(ranked[:k]) & relevant) / max(1, len(relevant))
    reciprocal_rank = 1.0 / min(hits) if hits else 0.0
    return recall, reciprocal_rank


def run_benchmark(documents=None, queries=None, *, root=None, dataset_id="epli-fixed-v1"):
    documents = documents or {
        "doc-001": "amber evidence envelope preserves original bytes and provenance",
        "doc-002": "blue archive restores the original evidence envelope",
        "doc-003": "green index can be rebuilt from preserved manifests",
        "doc-004": "provenance records source identity but does not prove truth",
    }
    queries = queries or {"amber": {"doc-001"}, "archive": {"doc-002"}, "provenance": {"doc-004"}}
    owned_root = root is None
    temp = tempfile.TemporaryDirectory() if owned_root else None
    engine = EPLIEngine(root or Path(temp.name) / "epli")
    receipts = {}
    epli_ingest_start = time.perf_counter()
    for doc_id, text in documents.items():
        receipts[doc_id] = engine.seal_envelope(text.encode("utf-8"), source=SourceDescriptor(source_id="fixture:" + doc_id), media_type="text/plain", encoding="utf-8")
    epli_ingest_ms = (time.perf_counter() - epli_ingest_start) * 1000
    baseline_ingest_start = time.perf_counter()
    baseline = {key: value.encode("utf-8") for key, value in documents.items()}
    baseline_ingest_ms = (time.perf_counter() - baseline_ingest_start) * 1000

    epli_recall, epli_rr, base_recall, base_rr = [], [], [], []
    epli_retrieval_ms = base_retrieval_ms = 0.0
    for query, relevant in queries.items():
        start = time.perf_counter()
        for doc_id, receipt in receipts.items():
            engine.lazy_extract(receipt.envelope_id, query)
        found = engine.search(query, limit=len(documents))
        epli_retrieval_ms += (time.perf_counter() - start) * 1000
        ranked_epli = []
        for row in found:
            doc_id = next((key for key, receipt in receipts.items() if receipt.envelope_id == row["envelope_id"]), None)
            if doc_id and doc_id not in ranked_epli:
                ranked_epli.append(doc_id)
        recall, rr = _rank_metrics(ranked_epli, relevant)
        epli_recall.append(recall)
        epli_rr.append(rr)

        start = time.perf_counter()
        ranked_base = [doc_id for doc_id, raw in baseline.items() if query.encode("utf-8") in raw]
        base_retrieval_ms += (time.perf_counter() - start) * 1000
        recall, rr = _rank_metrics(ranked_base, relevant)
        base_recall.append(recall)
        base_rr.append(rr)

    raw_bytes = sum(p.stat().st_size for p in engine.raw_dir.rglob("*.bin"))
    manifest_bytes = sum(p.stat().st_size for p in engine.manifests_dir.glob("*.json"))
    derived_bytes = sum(p.stat().st_size for p in engine.derived_dir.glob("*.json"))
    base_bytes = sum(len(v) for v in baseline.values())
    result = {
        "dataset_id": dataset_id,
        "baseline": {"recall_at_10": sum(base_recall) / len(base_recall), "mrr": sum(base_rr) / len(base_rr),
                     "ingestion_ms": baseline_ingest_ms, "retrieval_ms": base_retrieval_ms, "storage_bytes": base_bytes},
        "epli": {"recall_at_10": sum(epli_recall) / len(epli_recall), "mrr": sum(epli_rr) / len(epli_rr),
                 "ingestion_ms": epli_ingest_ms, "retrieval_ms": epli_retrieval_ms,
                 "raw_bytes": raw_bytes, "manifest_bytes": manifest_bytes, "derived_bytes": derived_bytes,
                 "total_storage_bytes": raw_bytes + manifest_bytes + derived_bytes},
        "notes": ["Synthetic deterministic fixture only.", "Not a production workload benchmark.",
                  "Attribution and integrity are evaluated separately by the test suite."],
    }
    if temp:
        temp.cleanup()
    return result


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2, sort_keys=True))
