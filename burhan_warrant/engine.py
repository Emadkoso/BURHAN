"""Core Standalone Implementation of BURHAN-WARRANT-ENGINE v1 (Covenant ABI v1).

Enforces all 4 hard structural rules:
    1. No cross-premise stitching (single verified premise OR single coherent bridge
       must cover BOTH target_relation AND target_scope).
    2. No orphan bridges (bridging assumption must anchor to an existing verified premise_id).
    3. Resolvable evidence only (evidence_ref must resolve in evidence_registry with
       matching premise_id, assumption_id, verified=True, non-empty source_id & evidence_span).
    4. Conflict preservation (upstream CONTESTED / UNKNOWN flags are preserved untouched
       and world_verified_promotion is ALWAYS False).
"""

from __future__ import annotations

import hashlib
import json
from typing import Dict, List, Mapping, Optional, Set, Tuple

SCHEMA_VERSION = "warrant.v1"
ALLOWED_RELATIONS: Set[str] = {"predictive", "interventional", "descriptive", "unspecified"}
ALLOWED_LINK_STATUS: Set[str] = {"explicit", "ambiguous"}
ALLOWED_ASSUMPTION_STATUS: Set[str] = {"VERIFIED", "UNVERIFIED_ASSUMED", "ABSENT"}
ALLOWED_UPSTREAM_STATUS: Set[str] = {"OK", "UNKNOWN", "CONTESTED"}


class WarrantABIError(ValueError):
    """Raised when a WarrantRequest violates Covenant ABI v1."""


def _sha256_json(obj: object) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode("utf-8")).hexdigest()


def _non_empty_str(val: object) -> bool:
    return isinstance(val, str) and len(val.strip()) > 0


def validate_request(req: object) -> None:
    """Strictly validate a WarrantRequest v1 payload."""
    if not isinstance(req, dict):
        raise WarrantABIError("Request must be a JSON object")
    if req.get("schema_version") != SCHEMA_VERSION:
        raise WarrantABIError(f"Unsupported schema_version: {req.get('schema_version')!r}")
    if not _non_empty_str(req.get("request_id")):
        raise WarrantABIError("Missing or empty request_id")

    upstream = req.get("upstream_truth_status", "OK")
    if upstream not in ALLOWED_UPSTREAM_STATUS:
        raise WarrantABIError(f"Invalid upstream_truth_status: {upstream!r}")

    premises = req.get("premises")
    if not isinstance(premises, list) or len(premises) == 0:
        raise WarrantABIError("premises must be a non-empty list")
    seen_pids: Set[str] = set()
    for p in premises:
        if not isinstance(p, dict):
            raise WarrantABIError("Each premise must be an object")
        pid = p.get("premise_id")
        if not _non_empty_str(pid):
            raise WarrantABIError("Premise missing premise_id")
        if pid in seen_pids:
            raise WarrantABIError(f"Duplicate premise_id: {pid}")
        seen_pids.add(pid)
        if not _non_empty_str(p.get("source_id")):
            raise WarrantABIError(f"Premise {pid} missing source_id")
        if not isinstance(p.get("verified"), bool):
            raise WarrantABIError(f"Premise {pid} verified must be bool")
        if p.get("supports_relation") not in ALLOWED_RELATIONS:
            raise WarrantABIError(f"Premise {pid} invalid supports_relation: {p.get('supports_relation')!r}")
        if not _non_empty_str(p.get("scope")):
            raise WarrantABIError(f"Premise {pid} missing scope")
        if p.get("link_status") not in ALLOWED_LINK_STATUS:
            raise WarrantABIError(f"Premise {pid} invalid link_status: {p.get('link_status')!r}")

    decision = req.get("decision")
    if not isinstance(decision, dict):
        raise WarrantABIError("decision must be an object")
    if decision.get("target_relation") not in (ALLOWED_RELATIONS - {"unspecified"}):
        raise WarrantABIError(f"Invalid target_relation: {decision.get('target_relation')!r}")
    if not _non_empty_str(decision.get("target_scope")):
        raise WarrantABIError("decision missing target_scope")
    err_cost = decision.get("error_cost", 0.5)
    if isinstance(err_cost, bool) or not isinstance(err_cost, (int, float)) or not (0.0 <= float(err_cost) <= 1.0):
        raise WarrantABIError("decision.error_cost must be in [0.0, 1.0]")

    assumptions = decision.get("assumptions", [])
    if not isinstance(assumptions, list):
        raise WarrantABIError("decision.assumptions must be a list")
    for a in assumptions:
        if not isinstance(a, dict):
            raise WarrantABIError("Each assumption must be an object")
        if not _non_empty_str(a.get("assumption_id")):
            raise WarrantABIError("Assumption missing assumption_id")
        if a.get("status") not in ALLOWED_ASSUMPTION_STATUS:
            raise WarrantABIError(f"Invalid assumption status: {a.get('status')!r}")
        if not isinstance(a.get("source_verified", False), bool):
            raise WarrantABIError("Assumption source_verified must be bool")

    ev_reg = req.get("evidence_registry", [])
    if not isinstance(ev_reg, list):
        raise WarrantABIError("evidence_registry must be a list")
    seen_eids: Set[str] = set()
    for ev in ev_reg:
        if not isinstance(ev, dict):
            raise WarrantABIError("Each evidence record must be an object")
        eid = ev.get("evidence_id")
        if not _non_empty_str(eid):
            raise WarrantABIError("Evidence record missing evidence_id")
        if eid in seen_eids:
            raise WarrantABIError(f"Duplicate evidence_id: {eid}")
        seen_eids.add(eid)
        if not isinstance(ev.get("verified"), bool):
            raise WarrantABIError(f"Evidence {eid} verified must be bool")

    tests = req.get("available_tests", [])
    if not isinstance(tests, list):
        raise WarrantABIError("available_tests must be a list")


def _find_test(req: Mapping[str, object], token: str) -> Optional[str]:
    for test in req.get("available_tests", []):  # type: ignore[union-attr]
        if isinstance(test, dict) and token in str(test.get("action", "")):
            test_id = test.get("test_id")
            return test_id if isinstance(test_id, str) else None
    return None


def evaluate_warrant(req: dict) -> dict:
    """Evaluate a WarrantRequest v1 and return a sealed WarrantResponse v1."""
    validate_request(req)

    input_sha = _sha256_json(req)
    premises = req["premises"]
    decision = req["decision"]
    target_rel = decision["target_relation"]
    target_scope = decision["target_scope"]
    assumptions = decision.get("assumptions", [])
    upstream_status = req.get("upstream_truth_status", "OK")

    ev_by_id: Dict[str, dict] = {
        ev["evidence_id"]: ev for ev in req.get("evidence_registry", [])
    }

    def _build_response(
        verdict: str,
        location: str,
        resolved_eids: List[str],
        missing_test_id: Optional[str],
    ) -> dict:
        # A structurally valid warrant cannot upgrade a non-OK upstream
        # truth state into an unconditional JUSTIFIED result. Keep the ABI v1
        # verdict vocabulary and preserve the original upstream state.
        if verdict == "JUSTIFIED" and upstream_status != "OK":
            verdict = "CONDITIONALLY_JUSTIFIED"
            location = "upstream_truth_status_not_ok"

        body = {
            "schema_version": SCHEMA_VERSION,
            "request_id": req["request_id"],
            "verdict": verdict,
            "warrant_location": location,
            "resolved_evidence_ids": sorted(set(resolved_eids)),
            "missing_evidence_test_id": missing_test_id,
            "validity_bounds": {
                "scope": target_scope,
                "upstream_truth_status": upstream_status,
                "conflicts_preserved": True,
                "world_verified_promotion": False,
            },
            "input_sha256": input_sha,
        }
        body["output_sha256"] = _sha256_json(body)
        return body

    # 1. Ambiguous / unspecified premise links
    if any(p["link_status"] == "ambiguous" or p["supports_relation"] == "unspecified" for p in premises):
        return _build_response(
            "UNDERDETERMINED",
            "ambiguous_premise_links",
            [],
            _find_test(req, "clarify_ambiguous"),
        )

    verified_premises = [p for p in premises if p["verified"] is True]
    verified_pids = {p["premise_id"] for p in verified_premises}

    # 2. Single coherent verified premise proving BOTH relation AND scope
    direct_hits = [
        p for p in verified_premises
        if p["supports_relation"] == target_rel and p["scope"] == target_scope
    ]
    if direct_hits:
        return _build_response("JUSTIFIED", "none", [], None)

    # 3. Single coherent bridging assumption anchored to a verified premise
    #    with resolvable evidence in evidence_registry
    coherent_bridges = [
        a for a in assumptions
        if a.get("premise_id") in verified_pids
        and a.get("bridges_relation") == target_rel
        and a.get("bridges_scope") == target_scope
    ]

    def _resolve_bridge_evidence(a: dict) -> Tuple[bool, Optional[str]]:
        ev_id = a.get("evidence_ref")
        if not _non_empty_str(ev_id) or ev_id not in ev_by_id:
            return False, None
        ev = ev_by_id[ev_id]
        ok = (
            ev.get("verified") is True
            and ev.get("premise_id") == a.get("premise_id")
            and ev.get("assumption_id") == a.get("assumption_id")
            and _non_empty_str(ev.get("source_id"))
            and _non_empty_str(ev.get("evidence_span"))
        )
        return ok, (ev_id if ok else None)

    resolved_valid: List[str] = []
    for assumption in coherent_bridges:
        if assumption.get("status") == "VERIFIED" and assumption.get("source_verified") is True:
            ok, evidence_id = _resolve_bridge_evidence(assumption)
            if ok and evidence_id is not None:
                resolved_valid.append(evidence_id)

    if resolved_valid:
        return _build_response("JUSTIFIED", "none", resolved_valid, None)

    if coherent_bridges:
        return _build_response(
            "CONDITIONALLY_JUSTIFIED",
            "unverified_assumption",
            [],
            _find_test(req, "verify_bridging_assumption"),
        )

    # 4. Localized structural mismatch (no cross-premise stitching)
    if any(p["supports_relation"] == target_rel for p in verified_premises):
        return _build_response(
            "INSUFFICIENT_WARRANT",
            "scope_mismatch",
            [],
            _find_test(req, "transportability"),
        )
    return _build_response(
        "INSUFFICIENT_WARRANT",
        "relation_mismatch",
        [],
        _find_test(req, "interventional"),
    )
