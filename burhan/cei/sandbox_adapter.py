"""Deterministic, in-process CEI sandbox adapter.

Only a fixed set of pure operations is supported. No shell, filesystem, network,
imports, dynamic evaluation, subprocesses, or external tools are reachable here.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import math

from burhan.cei.execution_fabric import (
    ExecutionPermit, ExecutionRequest, execution_request_fingerprint,
)

SANDBOX_ACTIONS = ("text.length", "text.contains", "number.add", "number.compare")


def _utc(name, value):
    if not isinstance(value, str) or not value.endswith("Z") or "T" not in value:
        raise ValueError(name + " must be an ISO-8601 UTC timestamp ending in Z")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise ValueError(name + " must be a valid ISO-8601 timestamp") from exc
    if parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise ValueError(name + " must use UTC")
    return parsed


def _canonical_json(value):
    try:
        return json.dumps(
            value, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("parameters and outputs must be finite JSON values") from exc


def parameters_digest(parameters):
    if not isinstance(parameters, dict):
        raise TypeError("parameters must be a JSON object")
    return hashlib.sha256(_canonical_json(parameters).encode("utf-8")).hexdigest()


def _number(name, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(name + " must be a finite number")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(name + " must be a finite number")
    return value


def _evaluate(action, parameters):
    if action == "text.length":
        if set(parameters) != {"text"} or not isinstance(parameters["text"], str):
            raise ValueError("text.length requires exactly one string field: text")
        return {"length": len(parameters["text"])}
    if action == "text.contains":
        if set(parameters) != {"text", "substring"}:
            raise ValueError("text.contains requires exactly: text, substring")
        if not all(isinstance(parameters[k], str) for k in ("text", "substring")):
            raise TypeError("text and substring must be strings")
        return {"contains": parameters["substring"] in parameters["text"]}
    if action == "number.add":
        if set(parameters) != {"left", "right"}:
            raise ValueError("number.add requires exactly: left, right")
        return {"value": _number("left", parameters["left"]) +
                         _number("right", parameters["right"])}
    if action == "number.compare":
        if set(parameters) != {"left", "right"}:
            raise ValueError("number.compare requires exactly: left, right")
        left = _number("left", parameters["left"])
        right = _number("right", parameters["right"])
        return {"ordering": "LESS" if left < right else
                "GREATER" if left > right else "EQUAL"}
    raise ValueError("action is not in the sandbox allowlist")


@dataclass(frozen=True)
class SandboxExecutionResult:
    status: str
    request_ref: str
    action: str
    dry_run: bool
    output_json: str = ""
    output_ref: str = ""
    limitation: str = (
        "Local deterministic computation only; this result is not an external "
        "effect, safety certification, or proof of domain correctness."
    )


def run_sandboxed_action(request, parameters, dry_run=True, permit=None,
                         executed_at=None):
    """Preview by default; execute only allowlisted pure operations with a permit."""
    if not isinstance(request, ExecutionRequest):
        raise TypeError("request must be an ExecutionRequest")
    if not isinstance(dry_run, bool):
        raise TypeError("dry_run must be a boolean")
    if request.action not in SANDBOX_ACTIONS:
        raise ValueError("request action is not in the sandbox allowlist")
    digest = parameters_digest(parameters)
    if digest != request.parameters_digest:
        raise ValueError("parameters do not match the request digest")
    fingerprint = execution_request_fingerprint(request)
    if dry_run:
        return SandboxExecutionResult("DRY_RUN", fingerprint, request.action, True)
    if not isinstance(permit, ExecutionPermit):
        raise ValueError("non-dry-run execution requires an ExecutionPermit")
    if permit.request_ref != fingerprint:
        raise ValueError("permit does not authorize this exact request")
    if not isinstance(executed_at, str):
        raise ValueError("executed_at is required for bounded permit validation")
    now = _utc("executed_at", executed_at)
    issued = _utc("permit.issued_at", permit.issued_at)
    expires = _utc("permit.expires_at", permit.expires_at)
    if now < issued or now >= expires:
        raise ValueError("execution time is outside the permit validity window")
    output = _evaluate(request.action, parameters)
    output_json = _canonical_json(output)
    output_digest = hashlib.sha256(output_json.encode("utf-8")).hexdigest()
    return SandboxExecutionResult(
        "EXECUTED", fingerprint, request.action, False,
        output_json, "sha256:" + output_digest,
    )
