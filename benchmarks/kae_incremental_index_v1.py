"""Offline append-versus-replay scaling probe for the KAE incremental index."""

from __future__ import annotations

import argparse
import json
import platform
import time
from typing import Dict, List

from burhan.kae_evidence_kernel import KnowledgeAccountabilityKernel


def run(sizes: List[int]) -> Dict[str, object]:
    rows = []
    for size in sizes:
        if isinstance(size, bool) or not isinstance(size, int) or size < 1:
            raise ValueError("sizes must be positive integers")
        kernel = KnowledgeAccountabilityKernel(max_paths=max(10_000, size + 1))
        started = time.perf_counter()
        for index in range(size):
            kernel.add_evidence(
                "evidence-%d" % index,
                "claim-%d" % index,
                "source-%d" % index,
                source_authenticated=True,
                content_verified=True,
                scope={"benchmark:global"},
            )
        append_ms = (time.perf_counter() - started) * 1000.0

        encoded = kernel.to_json()
        started = time.perf_counter()
        restored = KnowledgeAccountabilityKernel.from_json(
            encoded, max_paths=max(10_000, size + 1)
        )
        restore_ms = (time.perf_counter() - started) * 1000.0
        valid = (
            restored.verify_ledger()
            and len(restored.events) == size
            and restored.evidence == kernel.evidence
        )
        # Warm the immutable evaluation cache, then measure repeated read calls.
        restored.evaluate()
        query_started = time.perf_counter()
        for _ in range(1000):
            restored.evaluate()
        cached_query_ms = (time.perf_counter() - query_started) * 1000.0
        rows.append({
            "events": size,
            "append_total_ms": round(append_ms, 3),
            "append_ms_per_event": round(append_ms / size, 6),
            "restore_ms": round(restore_ms, 3),
            "cached_evaluate_1000_calls_ms": round(cached_query_ms, 3),
            "serialized_bytes": len(encoded.encode("utf-8")),
            "restored_events": len(restored.events),
            "ledger_valid": valid,
        })
    return {
        "benchmark": "burhan_kae_incremental_index_v1",
        "python": platform.python_version(),
        "sizes": rows,
        "overall_pass": all(row["ledger_valid"] for row in rows),
        "limitations": [
            "Timing is environment-specific and has no pass/fail latency threshold.",
            "Append cost is evaluated against ledger length, not payload construction cost.",
            "Restore intentionally replays the complete ledger and is expected to scale with history size.",
            "This is an in-repository deterministic benchmark, not an independent audit.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="kae-incremental-index-results.json")
    parser.add_argument("--sizes", default="100,1000,5000,10000")
    args = parser.parse_args()
    sizes = [int(part.strip()) for part in args.sizes.split(",") if part.strip()]
    report = run(sizes)
    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["overall_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
