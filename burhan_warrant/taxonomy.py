from __future__ import annotations
from typing import FrozenSet

TAXONOMY_VERSION = "burhan.taxonomy.v1"

STATEMENT_MODES: FrozenSet[str] = frozenset({
    "descriptive", "normative", "probabilistic_causal", "empirical_completed", "unspecified",
})
SUPPORTS_RELATIONS: FrozenSet[str] = frozenset({
    "predictive", "interventional", "descriptive", "unspecified",
})
SCOPES: FrozenSet[str] = frozenset({
    "policy_guidance", "in_vitro", "dev_staging", "district_pilot", "human_clinical",
    "production", "curated_pilot", "pre_deployment", "historical_benchmark", "unspecified",
})
SOURCE_REPORTED_UNCERTAINTY: FrozenSet[str] = frozenset({
    "none", "caveated_or_conditional", "debated_or_contested", "explicitly_unknown",
})
EXTERNAL_TRUTH_STATUS: FrozenSet[str] = frozenset({"OK", "UNKNOWN", "CONTESTED"})
LINK_STATUS: FrozenSet[str] = frozenset({"explicit", "ambiguous"})


def validate_taxonomy_values(
    *, statement_mode: str, supports_relation: str, scope: str,
    source_reported_uncertainty: str, external_truth_status: str, link_status: str,
) -> None:
    if statement_mode not in STATEMENT_MODES:
        raise ValueError(f"Invalid statement_mode: {statement_mode!r}")
    if supports_relation not in SUPPORTS_RELATIONS:
        raise ValueError(f"Invalid supports_relation: {supports_relation!r}")
    if scope not in SCOPES:
        raise ValueError(f"Invalid scope: {scope!r}")
    if source_reported_uncertainty not in SOURCE_REPORTED_UNCERTAINTY:
        raise ValueError(f"Invalid source_reported_uncertainty: {source_reported_uncertainty!r}")
    if external_truth_status not in EXTERNAL_TRUTH_STATUS:
        raise ValueError(f"Invalid external_truth_status: {external_truth_status!r}")
    if link_status not in LINK_STATUS:
        raise ValueError(f"Invalid link_status: {link_status!r}")
    if (supports_relation == "unspecified" or scope == "unspecified") and link_status == "explicit":
        raise ValueError("link_status cannot be 'explicit' when supports_relation or scope is 'unspecified'")
