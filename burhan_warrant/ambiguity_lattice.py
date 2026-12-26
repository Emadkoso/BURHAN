"""Conservative Ambiguity Lattice for BURHAN Warrant Pipeline (v1).

Opt-in, strictly additive module — does NOT modify `engine.py`, `taxonomy.py`,
`evidence_schema.py`, or `source_extractor.py`.

Problem solved:
  Forcing a Stage-1 LLM extractor to emit a single rigid label (`scope`,
  `supports_relation`, `statement_mode`) on genuinely ambiguous or normative
  prose causes silent misclassifications (e.g. `N600-10` scope miss in
  `EXP-JUST-06C` and normative prose labeled `interventional` in `EXP-JUST-06`).

Solution (pessimistic lattice meet, zero LLM calls):
  - Stage-1 emits candidate *sets* of plausible labels (or singletons when clear).
  - The lattice meet preserves ALL raw candidate sets for audit, then collapses
    multi-element or invalid/empty sets conservatively:
      * `external_truth_status`: CONTESTED > UNKNOWN > OK (worst-case dominates).
      * `source_reported_uncertainty`: explicitly_unknown > debated_or_contested
        > caveated_or_conditional > none.
      * `statement_mode`, `supports_relation`, `scope`: singleton valid value
        passes through; 0 or >1 distinct candidates collapse to `'unspecified'`.
      * Whenever `supports_relation` or `scope` or `statement_mode` collapses
        (or is ambiguous), `link_status` is forced to `'ambiguous'`.
  - Seals an immutable, SHA-256-hashed `AmbiguityEnvelope` that is completely
    blind to `target_claim` — guaranteeing `source_truth_invariance` AND
    fail-safe behavior on ambiguous excerpts.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Any, FrozenSet, Iterable, List, Mapping, Tuple

from .evidence_schema import SourceEvidenceRecord, build_source_evidence_record
from .taxonomy import (
    EXTERNAL_TRUTH_STATUS,
    LINK_STATUS,
    SCOPES,
    SOURCE_REPORTED_UNCERTAINTY,
    STATEMENT_MODES,
    SUPPORTS_RELATIONS,
)

LATTICE_VERSION = "burhan.ambiguity_lattice.v1"

# Pessimistic severity rankings (higher = more conservative / uncertain).
_TRUTH_SEVERITY = {
    "OK": 0,
    "UNKNOWN": 1,
    "CONTESTED": 2,
}

_UNCERTAINTY_SEVERITY = {
    "none": 0,
    "caveated_or_conditional": 1,
    "debated_or_contested": 2,
    "explicitly_unknown": 3,
}


def _sha256_canonical(obj: Any) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def _normalize_candidates(
    raw_value: Any,
    allowed: FrozenSet[str],
    default_value: str,
) -> Tuple[Tuple[str, ...], bool]:
    """Normalize a single value or iterable of values into a sorted unique tuple.

    Returns `(valid_candidates_tuple, had_invalid_or_empty)`.
    """
    had_issue = False
    if raw_value is None:
        return (default_value,), True

    if isinstance(raw_value, str):
        items: Iterable[Any] = [raw_value]
    elif isinstance(raw_value, (list, tuple, set, frozenset)):
        items = raw_value
    else:
        return (default_value,), True

    valid = set()
    for item in items:
        if isinstance(item, str) and item in allowed:
            valid.add(item)
        else:
            had_issue = True

    if not valid:
        return (default_value,), True
    return tuple(sorted(valid)), had_issue


@dataclass(frozen=True)
class AmbiguityCandidateSets:
    """Preserved raw candidate sets from blind Stage-1 extraction."""

    statement_modes: Tuple[str, ...]
    supports_relations: Tuple[str, ...]
    scopes: Tuple[str, ...]
    source_reported_uncertainties: Tuple[str, ...]
    external_truth_statuses: Tuple[str, ...]
    link_statuses: Tuple[str, ...]


@dataclass(frozen=True)
class AmbiguityEnvelope:
    """Immutable audit wrapper around a sealed `SourceEvidenceRecord`."""

    lattice_version: str
    candidates: AmbiguityCandidateSets
    ambiguity_detected: bool
    collapse_reasons: Tuple[str, ...]
    sealed_record: SourceEvidenceRecord
    envelope_sha256: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "lattice_version": self.lattice_version,
            "candidates": asdict(self.candidates),
            "ambiguity_detected": self.ambiguity_detected,
            "collapse_reasons": list(self.collapse_reasons),
            "sealed_record": self.sealed_record.to_dict(),
            "envelope_sha256": self.envelope_sha256,
        }


def resolve_ambiguity_envelope(
    *,
    premise_id: str,
    source_id: str,
    evidence_text: str,
    verified: bool,
    raw_extraction: Mapping[str, Any],
) -> AmbiguityEnvelope:
    """Apply pessimistic lattice meet to a claim-blind candidate extraction dict.

    Accepts either plural candidate lists (`scopes`, `supports_relations`, ...)
    or singular legacy fields (`scope`, `supports_relation`, ...).
    """
    if not isinstance(raw_extraction, Mapping):
        raise TypeError("raw_extraction must be a mapping")

    collapse_reasons: List[str] = []

    raw_modes = raw_extraction.get("statement_modes", raw_extraction.get("statement_mode"))
    raw_rels = raw_extraction.get("supports_relations", raw_extraction.get("supports_relation"))
    raw_scopes = raw_extraction.get("scopes", raw_extraction.get("scope"))
    raw_uncs = raw_extraction.get(
        "source_reported_uncertainties",
        raw_extraction.get("source_reported_uncertainty"),
    )
    raw_truths = raw_extraction.get(
        "external_truth_statuses",
        raw_extraction.get("external_truth_status"),
    )
    raw_links = raw_extraction.get("link_statuses", raw_extraction.get("link_status"))

    modes, mode_issue = _normalize_candidates(raw_modes, STATEMENT_MODES, "unspecified")
    rels, rel_issue = _normalize_candidates(raw_rels, SUPPORTS_RELATIONS, "unspecified")
    scopes, scope_issue = _normalize_candidates(raw_scopes, SCOPES, "unspecified")
    uncs, unc_issue = _normalize_candidates(
        raw_uncs, SOURCE_REPORTED_UNCERTAINTY, "explicitly_unknown"
    )
    truths, truth_issue = _normalize_candidates(raw_truths, EXTERNAL_TRUTH_STATUS, "UNKNOWN")
    links, link_issue = _normalize_candidates(raw_links, LINK_STATUS, "ambiguous")

    explicit_ambig_flag = bool(raw_extraction.get("is_ambiguous", False))

    # Axis 1: statement_mode (must be singleton & not unspecified)
    if mode_issue:
        collapse_reasons.append("statement_mode_invalid_or_missing")
    if len(modes) > 1:
        collapse_reasons.append(f"statement_mode_multi_candidate:{','.join(modes)}")
        effective_mode = "unspecified"
    else:
        effective_mode = modes[0]

    # Axis 2: supports_relation (must be singleton)
    if rel_issue:
        collapse_reasons.append("supports_relation_invalid_or_missing")
    if len(rels) > 1:
        collapse_reasons.append(f"supports_relation_multi_candidate:{','.join(rels)}")
        effective_rel = "unspecified"
    else:
        effective_rel = rels[0]

    # Axis 3: scope (must be singleton)
    if scope_issue:
        collapse_reasons.append("scope_invalid_or_missing")
    if len(scopes) > 1:
        collapse_reasons.append(f"scope_multi_candidate:{','.join(scopes)}")
        effective_scope = "unspecified"
    else:
        effective_scope = scopes[0]

    # Axis 4: source_reported_uncertainty (most conservative wins)
    if unc_issue:
        collapse_reasons.append("uncertainty_invalid_or_missing")
    effective_unc = max(uncs, key=lambda v: _UNCERTAINTY_SEVERITY[v])
    if len(uncs) > 1:
        collapse_reasons.append(f"uncertainty_pessimistic_meet:{effective_unc}")

    # Axis 5: external_truth_status (CONTESTED > UNKNOWN > OK)
    if truth_issue:
        collapse_reasons.append("external_truth_invalid_or_missing")
    effective_truth = max(truths, key=lambda v: _TRUTH_SEVERITY[v])
    if len(truths) > 1:
        collapse_reasons.append(f"external_truth_pessimistic_meet:{effective_truth}")

    # Axis 6: link_status (fail-closed to 'ambiguous' on any ambiguity)
    if link_issue:
        collapse_reasons.append("link_status_invalid_or_missing")
    if explicit_ambig_flag:
        collapse_reasons.append("extractor_flagged_ambiguous")

    ambiguity_detected = bool(
        explicit_ambig_flag
        or len(modes) > 1
        or len(rels) > 1
        or len(scopes) > 1
        or effective_mode == "unspecified"
        or effective_rel == "unspecified"
        or effective_scope == "unspecified"
        or "ambiguous" in links
    )

    if ambiguity_detected:
        effective_link = "ambiguous"
    else:
        effective_link = "explicit"

    sealed = build_source_evidence_record(
        premise_id=premise_id,
        source_id=source_id,
        evidence_text=evidence_text,
        verified=verified,
        statement_mode=effective_mode,
        supports_relation=effective_rel,
        scope=effective_scope,
        source_reported_uncertainty=effective_unc,
        external_truth_status=effective_truth,
        link_status=effective_link,
    )

    cands = AmbiguityCandidateSets(
        statement_modes=modes,
        supports_relations=rels,
        scopes=scopes,
        source_reported_uncertainties=uncs,
        external_truth_statuses=truths,
        link_statuses=links,
    )

    reasons_tuple = tuple(sorted(set(collapse_reasons)))
    payload = {
        "lattice_version": LATTICE_VERSION,
        "candidates": asdict(cands),
        "ambiguity_detected": ambiguity_detected,
        "collapse_reasons": list(reasons_tuple),
        "source_record_sha256": sealed.source_record_sha256,
    }
    return AmbiguityEnvelope(
        lattice_version=LATTICE_VERSION,
        candidates=cands,
        ambiguity_detected=ambiguity_detected,
        collapse_reasons=reasons_tuple,
        sealed_record=sealed,
        envelope_sha256=_sha256_canonical(payload),
    )