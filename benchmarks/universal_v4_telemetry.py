"""Per-call telemetry primitives for Universal V4 live adapters.

This module is deliberately provider-agnostic. It records request metadata before
and after a wrapped adapter call, without logging prompts or secrets. Provider
usage/model identity are recorded only when explicitly exposed by the adapter.
"""
from __future__ import annotations

import hashlib
import json
import time
from collections import Counter
from typing import Any


def _response_metadata(adapter: Any, result: Any) -> dict[str, Any]:
    """Extract only explicit provider metadata; never infer usage or model identity."""
    metadata: dict[str, Any] = {}
    if isinstance(result, dict):
        usage = result.get("usage")
        model = result.get("model")
        if isinstance(usage, dict):
            metadata["provider_usage"] = usage
        if isinstance(model, str) and model:
            metadata["returned_model"] = model
    history = getattr(adapter, "response_history", None)
    if isinstance(history, list) and history:
        latest = history[-1]
        if isinstance(latest, dict):
            usage = latest.get("usage")
            model = latest.get("model")
            if isinstance(usage, dict):
                metadata.setdefault("provider_usage", usage)
            if isinstance(model, str) and model:
                metadata.setdefault("returned_model", model)
    return metadata


class ProviderTelemetry:
    """Callable adapter wrapper with trial context and append-only call records."""

    def __init__(self, adapter: Any, requested_model: str = "") -> None:
        self.adapter = adapter
        self.requested_model = requested_model or None
        self.context: dict[str, Any] = {}
        self.records: list[dict[str, Any]] = []

    @property
    def response_history(self):
        return getattr(self.adapter, "response_history", [])

    def set_context(self, **context: Any) -> None:
        self.context = dict(context)

    def snapshot(self) -> int:
        return len(self.records)

    def records_since(self, offset: int) -> list[dict[str, Any]]:
        return [dict(item) for item in self.records[offset:]]

    def summary_since(self, offset: int) -> dict[str, Any]:
        records = self.records[offset:]
        stages = Counter(item["stage"] for item in records)
        return {
            "provider_calls": len(records),
            "estimated_prompt_bytes": sum(item["prompt_bytes"] for item in records),
            "estimated_prompt_tokens": sum(item["estimated_prompt_tokens"] for item in records),
            "latency_ms": sum(item["latency_ms"] for item in records),
            "stage_call_counts": dict(sorted(stages.items())),
            "provider_reported_usage_available": any(
                "provider_usage" in item for item in records
            ),
            "returned_model_ids": sorted({
                item["returned_model"] for item in records
                if item.get("returned_model")
            }),
        }

    def __call__(self, messages):
        serialized = json.dumps(messages, ensure_ascii=False, separators=(",", ":"))
        encoded = serialized.encode("utf-8")
        record = {
            **self.context,
            "call_index": len(self.records) + 1,
            "stage": self.context.get("stage", "unclassified"),
            "prompt_bytes": len(encoded),
            "estimated_prompt_tokens": (len(encoded) + 2) // 3,
            "prompt_sha256": hashlib.sha256(encoded).hexdigest(),
            "requested_model": self.requested_model,
        }
        started = time.perf_counter()
        try:
            result = self.adapter(messages)
        except Exception as exc:
            record.update({
                "latency_ms": round((time.perf_counter() - started) * 1000, 3),
                "provider_error": type(exc).__name__,
            })
            self.records.append(record)
            raise
        record["latency_ms"] = round((time.perf_counter() - started) * 1000, 3)
        record.update(_response_metadata(self.adapter, result))
        self.records.append(record)
        return result
