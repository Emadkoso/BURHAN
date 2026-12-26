"""Compositional Multi-Source Warrant Graph for BURHAN (v1).

Opt-in, strictly additive module — does NOT modify `burhan_core.py`,
`engine.py`, `shadow_adapter.py`, `taxonomy.py`, `evidence_schema.py`,
or `source_extractor.py`.

Connects sealed `SourceEvidenceRecord` objects from multiple documents into
a single deterministic, non-majority decision input for frozen
`burhan_warrant.engine.evaluate_warrant()`:

  1. Temporal `supersedes` lineage resolution (with cycle detection — cycles
     fail closed to `UNKNOWN` and preserve full audit visibility).
  2. Canonical-issuer anti-Sybil deduplication (repeated copies/reprints from
     the same canonical issuer count as ONE independent voice; all collapsed
     `source_id`s are recorded transparently).
  3. Non-majority conflict preservation (`supports` + `contradicts` among
     active independent voices ALWAYS yields `CONTESTED`, even 100 vs 1).
  4. Conservative scope & relation intersection across active supporting
     sources (disagreement collapses to `'unspecified'` + `'ambiguous'`).
  5. SHA-256-sealed `ComposedWarrantReport` with replay verification hash.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Any, Dict, FrozenSet, Iterable, List, Optional, Sequence, Set, Tuple

from .evidence_schema import SourceEvidenceRecord

COMPOSER_VERSION = "burhan.multi_source_composer.v1"

ALLOWED_POLARITIES: FrozenSet[str] = frozenset({
    "supports",
    "contradicts",
    "qualifies",
    "unspecified",
})

_TRUTH_SEVERITY = {
    "OK": 0,
    "UNKNOWN": 1,
    "CONTESTED": 2,
}


def _sha256_canonical(obj: Any) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()


@dataclass(frozen=True)
class SourceNode:
    """One sealed evidence record enriched with graph metadata for composition."""

    record: SourceEvidenceRecord
    canonical_issuer_id: str
    polarity: str = "supports"
    supersedes_ids: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.canonical_issuer_id.strip():
            raise ValueError("canonical_issuer_id must be non-empty")
        if self.polarity not in ALLOWED_POLARITIES:
            raise ValueError(f"Invalid polarity: {self.polarity!r}")


@dataclass(frozen=True)
class ComposedWarrantReport:
    """Deterministic, hash-sealed output of multi-source warrant composition."""

    composer_version: str
    request_id: str
    total_input_sources: int
    superseded_premise_ids: Tuple[str, ...]
    cycle_detected: bool
    sybil_collapsed_groups: Dict[str, Tuple[str, ...]]
    active_independent_premise_ids: Tuple[str, ...]
    effective_truth_status: str
    effective_scope: str
    effective_supports_relation: str
    effective_link_status: str
    conflict_preserved: bool
    scope_mismatch_detected: bool
    relation_mismatch_detected: bool
    warrant_request: Dict[str, Any]
    engine_result: Dict[str, Any]
    composition_sha256: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            **asdict(self),
            "superseded_premise_ids": list(self.superseded_premise_ids),
            "active_independent_premise_ids": list(self.active_independent_premise_ids),
            "sybil_collapsed_groups": {
                k: list(v) for k, v in self.sybil_collapsed_groups.items()
            },
        }


def _detect_supersedes_cycle(nodes_by_id: Dict[str, SourceNode]) -> bool:
    """Return True if any cycle exists in `supersedes_ids` edges."""
    state: Dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=visited

    def dfs(pid: str) -> bool:
        st = state.get(pid, 0)
        if st == 1:
            return True
        if st == 2:
            return False
        state[pid] = 1
        node = nodes_by_id.get(pid)
        if node is not None:
            for target_id in node.supersedes_ids:
                if target_id in nodes_by_id and dfs(target_id):
                    return True
        state[pid] = 2
        return False

    for pid in sorted(nodes_by_id.keys()):
        if state.get(pid, 0) == 0 and dfs(pid):
            return True
    return False


def compose_multi_source_warrant(
    *,
    request_id: str,
    nodes: Sequence[SourceNode],
    target_relation: str,
    target_scope: str,
    error_cost: float = 0.85,
    assumptions: Optional[List[Dict[str, Any]]] = None,
    evidence_registry: Optional[List[Dict[str, Any]]] = None,
    available_tests: Optional[List[str]] = None,
) -> ComposedWarrantReport:
    """Compose multiple sealed source records deterministically and call frozen `engine.py`."""
    from .engine import evaluate_warrant, validate_request

    if not request_id.strip():
        raise ValueError("request_id must be non-empty")

    # Sort deterministically by premise_id so input order never changes results.
    sorted_nodes = sorted(nodes, key=lambda n: n.record.premise_id)
    nodes_by_id: Dict[str, SourceNode] = {}
    for n in sorted_nodes:
        pid = n.record.premise_id
        if pid in nodes_by_id:
            raise ValueError(f"Duplicate premise_id in graph: {pid!r}")
        nodes_by_id[pid] = n

    # Step 1: Cycle detection & temporal `supersedes` resolution.
    cycle_detected = _detect_supersedes_cycle(nodes_by_id)
    superseded_ids: Set[str] = set()
    if not cycle_detected:
        for n in sorted_nodes:
            for old_id in n.supersedes_ids:
                if old_id in nodes_by_id and old_id != n.record.premise_id:
                    superseded_ids.add(old_id)

    surviving = [n for n in sorted_nodes if n.record.premise_id not in superseded_ids]

    # Step 2: Canonical-issuer anti-Sybil deduplication.
    # Group surviving nodes by canonical_issuer_id. If the same issuer publishes
    # multiple conflicting/different records on the same claim, preserve the MOST
    # CONSERVATIVE truth status and mark polarity conflict within the issuer.
    issuer_groups: Dict[str, List[SourceNode]] = {}
    for n in surviving:
        issuer_groups.setdefault(n.canonical_issuer_id, []).append(n)

    sybil_collapsed: Dict[str, Tuple[str, ...]] = {}
    active_representatives: List[SourceNode] = []
    internal_issuer_conflict = False

    for issuer_id in sorted(issuer_groups.keys()):
        group = sorted(issuer_groups[issuer_id], key=lambda x: x.record.premise_id)
        if len(group) > 1:
            sybil_collapsed[issuer_id] = tuple(x.record.premise_id for x in group)
            pols = {x.polarity for x in group}
            if "supports" in pols and "contradicts" in pols:
                internal_issuer_conflict = True
        # Choose deterministic representative (worst truth status first, then premise_id).
        rep = max(
            group,
            key=lambda x: (
                _TRUTH_SEVERITY.get(x.record.epistemic_truth.external_truth_status, 1),
                1 if x.polarity == "contradicts" else 0,
                x.record.premise_id,
            ),
        )
        active_representatives.append(rep)

    # Step 3: Non-majority conflict preservation & pessimistic truth meet.
    if not active_representatives:
        effective_truth = "UNKNOWN"
        conflict_preserved = False
        effective_scope = "unspecified"
        effective_rel = "unspecified"
        effective_link = "ambiguous"
        scope_mismatch = False
        rel_mismatch = False
    else:
        polarities: Set[str] = {n.polarity for n in active_representatives}
        # Also include any non-representative polarities inside collapsed groups.
        for n in surviving:
            polarities.add(n.polarity)

        has_support = "supports" in polarities
        has_contradict = "contradicts" in polarities
        conflict_preserved = bool(internal_issuer_conflict or (has_support and has_contradict))

        worst_truth = max(
            (n.record.epistemic_truth.external_truth_status for n in surviving),
            key=lambda v: _TRUTH_SEVERITY.get(v, 1),
        )

        if conflict_preserved or worst_truth == "CONTESTED":
            effective_truth = "CONTESTED"
            conflict_preserved = True
        elif cycle_detected or worst_truth == "UNKNOWN":
            effective_truth = "UNKNOWN"
        else:
            effective_truth = "OK"

        # Step 4: Conservative scope & relation intersection across surviving supporting voices.
        support_nodes = [n for n in active_representatives if n.polarity == "supports"]
        basis_nodes = support_nodes if support_nodes else active_representatives

        scopes = {n.record.warrant_signature.scope for n in basis_nodes}
        rels = {n.record.warrant_signature.supports_relation for n in basis_nodes}
        links = {n.record.warrant_signature.link_status for n in basis_nodes}

        scope_mismatch = len(scopes) > 1
        rel_mismatch = len(rels) > 1

        if scope_mismatch or "unspecified" in scopes:
            effective_scope = "unspecified"
        else:
            effective_scope = next(iter(scopes))

        if rel_mismatch or "unspecified" in rels:
            effective_rel = "unspecified"
        else:
            effective_rel = next(iter(rels))

        # Qualifiers, cycles, conflicts, mismatches, or ambiguous links force 'ambiguous'.
        if (
            cycle_detected
            or conflict_preserved
            or scope_mismatch
            or rel_mismatch
            or effective_scope == "unspecified"
            or effective_rel == "unspecified"
            or "qualifies" in polarities
            or "unspecified" in polarities
            or "ambiguous" in links
        ):
            effective_link = "ambiguous"
        else:
            effective_link = "explicit"

    # Step 5: Project into frozen Covenant ABI v1 WarrantRequest & run engine.py.
    premises_payload = [
        {
            "premise_id": n.record.premise_id,
            "source_id": n.record.provenance.source_id,
            "verified": n.record.provenance.verified,
            "supports_relation": effective_rel,
            "scope": effective_scope,
            "link_status": effective_link,
        }
        for n in active_representatives
    ]

    warrant_request: Dict[str, Any] = {
        "schema_version": "warrant.v1",
        "request_id": request_id,
        "upstream_truth_status": effective_truth,
        "premises": premises_payload,
        "decision": {
            "target_relation": target_relation,
            "target_scope": target_scope,
            "error_cost": error_cost,
            "assumptions": list(assumptions or []),
        },
        "evidence_registry": list(evidence_registry or []),
        "available_tests": list(
            available_tests
            or ["verify_bridging_assumption", "transportability_audit", "interventional_rct"]
        ),
    }

    if not premises_payload:
        engine_result = {
            "schema_version": "warrant.v1",
            "request_id": request_id,
            "verdict": "UNDERDETERMINED",
            "reason": "no_active_sources",
            "failed_gates": ["EMPTY_PREMISE_SET"],
        }
    else:
        validate_request(warrant_request)
        engine_result = evaluate_warrant(warrant_request)

    active_ids = tuple(n.record.premise_id for n in active_representatives)
    superseded_tuple = tuple(sorted(superseded_ids))

    seal_payload = {
        "composer_version": COMPOSER_VERSION,
        "request_id": request_id,
        "superseded_premise_ids": list(superseded_tuple),
        "cycle_detected": cycle_detected,
        "sybil_collapsed_groups": {k: list(v) for k, v in sybil_collapsed.items()},
        "active_independent_premise_ids": list(active_ids),
        "effective_truth_status": effective_truth,
        "effective_scope": effective_scope,
        "effective_supports_relation": effective_rel,
        "effective_link_status": effective_link,
        "conflict_preserved": conflict_preserved,
        "scope_mismatch_detected": scope_mismatch,
        "relation_mismatch_detected": rel_mismatch,
        "input_hashes": [n.record.source_record_sha256 for n in sorted_nodes],
        "engine_verdict": engine_result.get("verdict"),
    }

    return ComposedWarrantReport(
        composer_version=COMPOSER_VERSION,
        request_id=request_id,
        total_input_sources=len(sorted_nodes),
        superseded_premise_ids=superseded_tuple,
        cycle_detected=cycle_detected,
        sybil_collapsed_groups=sybil_collapsed,
        active_independent_premise_ids=active_ids,
        effective_truth_status=effective_truth,
        effective_scope=effective_scope,
        effective_supports_relation=effective_rel,
        effective_link_status=effective_link,
        conflict_preserved=conflict_preserved,
        scope_mismatch_detected=scope_mismatch,
        relation_mismatch_detected=rel_mismatch,
        warrant_request=warrant_request,
        engine_result=engine_result,
        composition_sha256=_sha256_canonical(seal_payload),
    )