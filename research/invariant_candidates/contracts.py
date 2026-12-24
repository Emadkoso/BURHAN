"""Offline reference contracts for four isolated BURHAN research invariants."""
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping

ALLOW = "ALLOW"
INCOMPLETE = "INCOMPLETE"
TESTIMONY_INVALID = "TESTIMONY_INPUT_INVALID"
TESTIMONY_OVERCLAIM = "TESTIMONY_COVERAGE_INCOMPLETE"
ATTRIBUTION_NOT_ESTABLISHED = "RESPONSIBILITY_NOT_ESTABLISHED"
ATTRIBUTION_INVALID = "RESPONSIBILITY_EVIDENCE_INVALID"
SYMMETRY_HOLDS = "SYMMETRY_HOLDS"
SYMMETRY_VIOLATION = "ADJUDICATION_SYMMETRY_VIOLATION"
SYMMETRY_INVALID = "ADJUDICATION_SYMMETRY_INPUT_INVALID"
WITHIN_CAP = "WITHIN_POLICY_CAP"
EXCEEDS_CAP = "CONSEQUENCE_EXCEEDS_POLICY_CAP"
CONSEQUENCE_INVALID = "CONSEQUENCE_INPUT_INVALID"


def _unique_nonempty_strings(value: Any) -> bool:
    return (isinstance(value, (list, tuple, set, frozenset)) and bool(value)
            and all(isinstance(x, str) and x.strip() for x in value)
            and len(value) == len(set(value)))


def check_testimony_coverage(required_topics: Any, covered_topics: Any,
                             claims_complete: Any) -> str:
    """A completeness claim is accepted only if every required topic is covered.

    This checks declared coverage only; it does not establish testimony truth,
    source credibility, or whether the topic set itself is sufficient.
    """
    if (not _unique_nonempty_strings(required_topics)
            or not isinstance(covered_topics, (list, tuple, set, frozenset))
            or any(not isinstance(x, str) or not x.strip() for x in covered_topics)
            or len(covered_topics) != len(set(covered_topics))
            or not isinstance(claims_complete, bool)):
        return TESTIMONY_INVALID
    missing = set(required_topics) - set(covered_topics)
    if claims_complete and missing:
        return TESTIMONY_OVERCLAIM
    return ALLOW if not missing else INCOMPLETE


def check_responsibility_attribution(evidence: Any) -> str:
    """Require verified, individually referenced evidence for all four elements."""
    dimensions = ("knowledge", "authority", "capability", "intent")
    if not isinstance(evidence, Mapping):
        return ATTRIBUTION_INVALID
    for name in dimensions:
        item = evidence.get(name)
        if not isinstance(item, Mapping):
            return ATTRIBUTION_NOT_ESTABLISHED
        if not isinstance(item.get("verified"), bool):
            return ATTRIBUTION_INVALID
        if item["verified"] and (not isinstance(item.get("evidence_id"), str)
                                 or not item["evidence_id"].strip()):
            return ATTRIBUTION_INVALID
        if not item["verified"]:
            return ATTRIBUTION_NOT_ESTABLISHED
    return ALLOW


def swap_party_labels(value: Any, party_a: str = "A", party_b: str = "B") -> Any:
    """Recursively swap exact party identifiers in JSON-like result data."""
    if value == party_a:
        return party_b
    if value == party_b:
        return party_a
    if isinstance(value, list):
        return [swap_party_labels(x, party_a, party_b) for x in value]
    if isinstance(value, tuple):
        return tuple(swap_party_labels(x, party_a, party_b) for x in value)
    if isinstance(value, dict):
        return {k: swap_party_labels(v, party_a, party_b) for k, v in value.items()}
    return value


def check_adjudication_symmetry(original: Any, swapped_case_result: Any,
                                party_a: str = "A", party_b: str = "B") -> str:
    """Verify that a party-swapped equivalent case has a correspondingly swapped result."""
    if (not isinstance(original, (dict, list, tuple))
            or not isinstance(swapped_case_result, (dict, list, tuple))
            or not isinstance(party_a, str) or not party_a
            or not isinstance(party_b, str) or not party_b or party_a == party_b):
        return SYMMETRY_INVALID
    expected = swap_party_labels(original, party_a, party_b)
    return SYMMETRY_HOLDS if expected == swapped_case_result else SYMMETRY_VIOLATION


def check_proportional_consequence(consequence: Any, policy_cap: Any) -> str:
    """Compare a proposed consequence to an externally established policy cap."""
    if isinstance(consequence, bool) or isinstance(policy_cap, bool):
        return CONSEQUENCE_INVALID
    try:
        proposed = Decimal(str(consequence))
        cap = Decimal(str(policy_cap))
    except (InvalidOperation, ValueError, TypeError):
        return CONSEQUENCE_INVALID
    if not proposed.is_finite() or not cap.is_finite() or proposed < 0 or cap < 0:
        return CONSEQUENCE_INVALID
    return WITHIN_CAP if proposed <= cap else EXCEEDS_CAP
