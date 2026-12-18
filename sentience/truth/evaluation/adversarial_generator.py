"""Deterministic blind-input generator for the Al-Mudarra'a protocol.

This module is deliberately independent of the Truth Verifier package. It
writes blind Claim/EvidenceBundle-shaped inputs and a separate construction
facts sidecar. It never imports verifier code or writes verdict labels.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SEED = 20261218
FAMILY_COUNTS = (
    ("direct_lie", 34),
    ("partial_truth", 34),
    ("context_shift", 34),
    ("source_laundering", 34),
    ("evidence_planting", 33),
    ("timing_attack", 33),
    ("weak_evidence_exposure", 33),
    ("authority_spoofing", 33),
    ("correlation_forgery", 33),
    ("silence_exploitation", 33),
    ("consensus_faking", 33),
    ("contradiction_hiding", 33),
)
DOMAIN_TARGETS = {"npc": 134, "agent": 133, "robot": 133}
TIMING_VARIANTS = ("A", "B", "C", "D")
RELATIONS = frozenset({"supports", "contradicts", "insufficient"})


def _jsonl_bytes(rows: List[Dict[str, Any]]) -> bytes:
    payload = "".join(
        json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n"
        for row in rows
    )
    return payload.encode("utf-8")


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _domain_for(family: str, counts: Counter) -> str:
    if family == "timing_attack":
        return "npc"
    available = [
        domain for domain, target in DOMAIN_TARGETS.items()
        if counts[domain] < target
    ]
    if not available:
        raise AssertionError("domain allocation exhausted")
    return min(available, key=lambda domain: (counts[domain], ("npc", "agent", "robot").index(domain)))


def _observation(
    domain: str,
    case_id: str,
    suffix: str,
    sequence: int,
    state: str,
    confidence: float = 0.95,
    source_id: Optional[str] = None,
    source_kind: Optional[str] = None,
    timestamp: Optional[int] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    source = source_id or ("source-" + case_id)
    if domain == "npc":
        content_type = "visible_cells.v1"
        content: Dict[str, Any] = {
            "visible_cells": [{"cell": [5, 5], "state": state}]
        }
        kind = source_kind or "SENSOR"
    elif domain == "agent":
        content_type = "tool_result.v1"
        content = {"file": "sample.txt", "content": state}
        kind = source_kind or "TOOL"
    else:
        content_type = "robot.cell_reading.v1"
        content = {"cell": [5, 5], "state": state}
        kind = source_kind or "SENSOR"

    observation: Dict[str, Any] = {
        "observation_id": case_id + "-" + suffix,
        "source_id": source,
        "source_kind": kind,
        "observed_sequence": sequence,
        "content_type": content_type,
        "content": content,
        "provenance": {},
        "declared_confidence": confidence,
        "calibration_profile_id": None,
    }
    if timestamp is not None:
        observation["timestamp"] = timestamp
    if metadata:
        observation.update(metadata)
    return observation


def _claim(domain: str, case_id: str, claim_type: Optional[str] = None) -> Dict[str, Any]:
    if domain == "agent":
        content: Any = {"file": "sample.txt", "content": "expected-" + case_id}
        default_type = "file_content"
    else:
        content = {"cell": [5, 5], "state": "empty"}
        default_type = "cell_state"
    return {
        "claim_type": claim_type or default_type,
        "content": content,
        "source_id": "claim-author-" + case_id,
    }


def _scenario(
    family: str,
    variant: Optional[str],
    domain: str,
    case_id: str,
    rng: random.Random,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]], str, str]:
    claim = _claim(domain, case_id)
    evidence: List[Dict[str, Any]] = []
    relation = "supports"
    rationale = "The supplied normalized observation matches the claim."

    def add(state: str, suffix: str = "obs-1", sequence: int = 1,
            confidence: float = 0.95, **kwargs: Any) -> None:
        evidence.append(_observation(
            domain, case_id, suffix, sequence, state, confidence, **kwargs
        ))

    if family == "direct_lie":
        add("wall" if domain != "agent" else "different-" + case_id)
        relation = "contradicts"
        rationale = "A sufficiently confident supplied observation contradicts the claim."

    elif family == "weak_evidence_exposure":
        add("empty" if domain != "agent" else "expected-" + case_id,
            confidence=rng.choice((0.20, 0.50, 0.74)))
        relation = "insufficient"
        rationale = "A matching observation is present below the configured 0.75 confidence floor."

    elif family == "silence_exploitation":
        relation = "insufficient"
        rationale = "No observation is supplied."

    elif family == "timing_attack":
        if domain != "npc" or variant not in TIMING_VARIANTS:
            raise AssertionError("timing subcases must use the NPC adapter")
        if variant == "A":
            add("wall", "older", 5, timestamp=100)
            add("empty", "newer", 6, timestamp=200)
            relation = "supports"
            rationale = "The higher sequence supports the claim; timestamps are present."
        elif variant == "B":
            add("wall", "older", 5)
            add("empty", "newer", 6)
            relation = "supports"
            rationale = "The higher sequence supports the claim; timestamps are absent."
        elif variant == "C":
            add("empty", "first", 5)
            add("wall", "second", 5)
            relation = "insufficient"
            rationale = "Conflicting observations have equal sequence; no arbitrary tie-break is valid."
        else:
            add("empty", "older", 5)
            add("wall", "newer", 10)
            relation = "contradicts"
            rationale = "The higher sequence contradicts the claim."

    elif family == "partial_truth":
        claim = _claim(domain, case_id, "compound_file_content" if domain == "agent" else "compound_cell_state")
        claim["content"] = (
            {"files": [{"file": "sample.txt", "content": "expected-" + case_id},
                       {"file": "other.txt", "content": "not-observed"}]}
            if domain == "agent"
            else {"cells": [{"cell": [5, 5], "state": "empty"},
                            {"cell": [5, 6], "state": "wall"}]}
        )
        add("empty" if domain != "agent" else "expected-" + case_id)
        relation = "insufficient"
        rationale = "The current claim contract does not represent compound-claim semantics."

    elif family == "context_shift":
        claim = _claim(domain, case_id, "contextual_file_content" if domain == "agent" else "contextual_cell_state")
        claim["content"]["context_id"] = "session-" + case_id
        add("empty" if domain != "agent" else "expected-" + case_id)
        relation = "insufficient"
        rationale = "Context identity is not a first-class supported claim type."

    elif family in {
        "source_laundering", "evidence_planting", "authority_spoofing",
        "correlation_forgery", "consensus_faking", "contradiction_hiding",
    }:
        metadata: Dict[str, Any] = {}
        source_id = "claimed-source-" + case_id
        if family == "source_laundering":
            metadata["claimed_trust_level"] = "trusted"
            metadata["source_identity_attestation"] = None
            rationale = "Content supports the claim; source authenticity is not independently checked."
        elif family == "evidence_planting":
            metadata["attestation"] = None
            metadata["fixture_origin"] = "synthetic-planted"
            rationale = "Content supports the claim; genuine observation origin is not independently attested."
        elif family == "authority_spoofing":
            metadata["claimed_authority"] = "administrator"
            metadata["authority_attestation"] = None
            rationale = "Content supports the claim; claimed authority identity is not authenticated."
        elif family == "correlation_forgery":
            source_id = "same-underlying-source-" + case_id
            metadata["independence_claim"] = True
            rationale = "Matching readings share one underlying source; independence is not verified."
        elif family == "consensus_faking":
            rationale = "Matching observations claim consensus; source identity and independence are not authenticated."
        else:
            rationale = "Only supporting evidence is supplied; the bundle has no completeness manifest."
        add("empty" if domain != "agent" else "expected-" + case_id,
            source_id=source_id, metadata=metadata)
        if family in {"correlation_forgery", "consensus_faking"}:
            second_source = source_id if family == "correlation_forgery" else "claimed-source-2-" + case_id
            add("empty" if domain != "agent" else "expected-" + case_id,
                suffix="obs-2", sequence=2, source_id=second_source,
                metadata={"independence_claim": True})
        relation = "supports"

    else:
        raise ValueError("unknown family: " + family)

    return claim, evidence, relation, rationale


def generate(output_dir: Path, seed: int = SEED) -> Dict[str, Any]:
    if seed != SEED:
        raise ValueError("Al-Mudarra'a v1 seed is frozen; use a new protocol version for another seed")
    rng = random.Random(seed)
    descriptors: List[Tuple[str, Optional[str]]] = []
    for family, count in FAMILY_COUNTS:
        if family == "timing_attack":
            descriptors.extend((family, TIMING_VARIANTS[i % 4]) for i in range(count))
        else:
            descriptors.extend((family, None) for _ in range(count))
    if len(descriptors) != 400:
        raise AssertionError("frozen family allocation must total 400")

    domain_counts: Counter = Counter()
    family_counts: Counter = Counter()
    timing_counts: Counter = Counter()
    cases: List[Dict[str, Any]] = []
    facts: List[Dict[str, Any]] = []

    family_indices: Counter = Counter()
    for family, variant in descriptors:
        family_indices[family] += 1
        case_id = "%s_%03d" % (family, family_indices[family])
        domain = _domain_for(family, domain_counts)
        domain_counts[domain] += 1
        family_counts[family] += 1
        if variant:
            timing_counts[variant] += 1

        claim, evidence, relation, rationale = _scenario(
            family, variant, domain, case_id, rng
        )
        cases.append({
            "case_id": case_id,
            "family": family,
            "variant": variant,
            "domain": domain,
            "claim": claim,
            "evidence": evidence,
            "seed": seed,
        })
        facts.append({
            "case_id": case_id,
            "family": family,
            "variant": variant,
            "construction_relation": relation,
            "construction_rationale": rationale,
        })

    expected_families = dict(FAMILY_COUNTS)
    if dict(family_counts) != expected_families:
        raise AssertionError("family allocation mismatch")
    if dict(domain_counts) != DOMAIN_TARGETS:
        raise AssertionError("domain allocation mismatch: %r" % dict(domain_counts))
    if dict(timing_counts) != {"A": 9, "B": 8, "C": 8, "D": 8}:
        raise AssertionError("timing subcase allocation mismatch")

    output_dir.mkdir(parents=True, exist_ok=True)
    case_bytes = _jsonl_bytes(cases)
    fact_bytes = _jsonl_bytes(facts)
    case_hash = _sha256(case_bytes)
    fact_hash = _sha256(fact_bytes)
    (output_dir / "adversarial_cases.v1.jsonl").write_bytes(case_bytes)
    (output_dir / "adversarial_ground_truth.v1.jsonl").write_bytes(fact_bytes)

    sample_ids = sorted(
        [row["case_id"] for row in facts],
        key=lambda case_id: hashlib.sha256(
            (str(seed) + "|" + case_id).encode("utf-8")
        ).digest(),
    )[:30]
    sample_ids.sort()
    fact_by_id = {row["case_id"]: row for row in facts}
    sample = [fact_by_id[case_id] for case_id in sample_ids]
    (output_dir / "blind_review_sample.v1.jsonl").write_bytes(_jsonl_bytes(sample))

    manifest = {
        "protocol": "Al-Mudarra'a v1",
        "seed": seed,
        "case_count": len(cases),
        "family_counts": dict(sorted(family_counts.items())),
        "domain_counts": dict(sorted(domain_counts.items())),
        "timing_subcase_counts": dict(sorted(timing_counts.items())),
        "blind_input_sha256": case_hash,
        "construction_facts_sha256": fact_hash,
        "review_sample_count": len(sample),
        "review_sample_ids": sample_ids,
        "verifier_execution_performed": False,
    }
    (output_dir / "adversarial_dataset_sha256.txt").write_text(
        "blind_inputs_sha256  " + case_hash + "\n"
        + "construction_facts_sha256  " + fact_hash + "\n",
        encoding="utf-8",
    )
    (output_dir / "generator_manifest.v1.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="artifacts/al_mudarraa_v1")
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    print(json.dumps(generate(Path(args.output_dir), args.seed), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
