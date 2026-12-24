import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from burhan.runtime_invariants import (
    FilePolicyProvider,
    PolicyProviderError,
    authorize_disclosure,
    enforce_consequence_cap,
    responsibility_attribution_allowed,
    testimony_coverage_state,
)


NOW = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)


class Provider:
    def __init__(self, grant=None, cap=None, error=None):
        self.grant = grant
        self.cap = cap
        self.error = error

    def get_disclosure_grant(self, purpose, recipient):
        if self.error:
            raise self.error
        return self.grant

    def get_consequence_cap(self, consequence_type):
        if self.error:
            raise self.error
        return self.cap


def grant(**updates):
    value = {
        "purpose": "mcp:burhan_recall",
        "recipient": "mcp_client",
        "authorized_fields": ["facts", "entity", "slot"],
        "expires_at": "2026-12-25T00:00:00Z",
        "revoked": False,
    }
    value.update(updates)
    return value


def test_disclosure_projects_fields_recursively():
    payload = {
        "facts": [{"entity": "project", "slot": "status", "value": "active"}],
        "secret": "must-not-leak",
    }
    result = authorize_disclosure(
        Provider(grant=grant()), purpose="mcp:burhan_recall",
        recipient="mcp_client", payload=payload, now=NOW,
    )
    assert result == {"facts": [{"entity": "project", "slot": "status"}]}


@pytest.mark.parametrize("provider", [None, Provider(grant=None)])
def test_disclosure_fails_closed_without_provider_or_grant(provider):
    with pytest.raises(PolicyProviderError):
        authorize_disclosure(
            provider, purpose="mcp:burhan_recall", recipient="mcp_client",
            payload={"facts": []}, now=NOW,
        )


def test_request_payload_cannot_supply_its_own_grant():
    payload = {
        "facts": [],
        "grant": grant(),
        "authorized_fields": ["facts"],
    }
    with pytest.raises(PolicyProviderError):
        authorize_disclosure(
            None, purpose="mcp:burhan_recall", recipient="mcp_client",
            payload=payload, now=NOW,
        )


def test_disclosure_provider_exception_fails_closed():
    with pytest.raises(PolicyProviderError, match="provider failed"):
        authorize_disclosure(
            Provider(error=RuntimeError("offline")),
            purpose="mcp:burhan_recall", recipient="mcp_client",
            payload={"facts": []}, now=NOW,
        )


@pytest.mark.parametrize("updates", [
    {"purpose": "other"},
    {"recipient": "other"},
    {"revoked": True},
    {"revoked": "false"},
    {"authorized_fields": []},
    {"authorized_fields": ["facts", "facts"]},
    {"authorized_fields": ["facts", 3]},
    {"expires_at": "not-a-date"},
    {"expires_at": "2026-12-25T00:00:00"},
])
def test_malformed_mismatched_or_revoked_grants_fail_closed(updates):
    with pytest.raises(PolicyProviderError):
        authorize_disclosure(
            Provider(grant=grant(**updates)),
            purpose="mcp:burhan_recall", recipient="mcp_client",
            payload={"facts": []}, now=NOW,
        )


def test_expiry_is_exclusive_at_exact_boundary():
    boundary = datetime(2026, 12, 25, 0, 0, tzinfo=timezone.utc)
    with pytest.raises(PolicyProviderError, match="expired"):
        authorize_disclosure(
            Provider(grant=grant()), purpose="mcp:burhan_recall",
            recipient="mcp_client", payload={"facts": []}, now=boundary,
        )


def test_disclosure_rejects_empty_projection():
    with pytest.raises(PolicyProviderError, match="no authorized"):
        authorize_disclosure(
            Provider(grant=grant()), purpose="mcp:burhan_recall",
            recipient="mcp_client", payload={"secret": "x"}, now=NOW,
        )


def test_file_policy_provider_loads_host_owned_policy(tmp_path):
    path = tmp_path / "policy.json"
    path.write_text(json.dumps({
        "schema_version": 1,
        "disclosure_grants": [grant()],
        "consequence_caps": [{"consequence_type": "reputation", "max_amount": 3}],
    }), encoding="utf-8")
    provider = FilePolicyProvider(path)
    assert provider.get_disclosure_grant("mcp:burhan_recall", "mcp_client") == grant()
    assert provider.get_consequence_cap("reputation")["max_amount"] == 3


def test_file_policy_provider_malformed_file_fails_closed(tmp_path):
    path = tmp_path / "policy.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(PolicyProviderError):
        FilePolicyProvider(path).get_disclosure_grant("p", "r")


def test_file_policy_provider_rejects_malformed_unrelated_entries(tmp_path):
    path = tmp_path / "policy.json"
    path.write_text(json.dumps({
        "schema_version": 1,
        "disclosure_grants": [{
            "purpose": "other", "recipient": "client",
            "authorized_fields": [], "expires_at": "2027-01-01T00:00:00Z",
            "revoked": False,
        }],
        "consequence_caps": [],
    }), encoding="utf-8")
    with pytest.raises(PolicyProviderError):
        FilePolicyProvider(path).get_disclosure_grant("not-present", "client")


def test_consequence_requires_host_policy_and_respects_cap():
    provider = Provider(cap={"consequence_type": "reputation", "max_amount": 3})
    enforce_consequence_cap(provider, consequence_type="reputation", proposed_amount=3)
    enforce_consequence_cap(provider, consequence_type="reputation", proposed_amount=2)
    with pytest.raises(PolicyProviderError, match="cap exceeded"):
        enforce_consequence_cap(provider, consequence_type="reputation", proposed_amount=4)


@pytest.mark.parametrize("amount", [True, -1, float("nan"), float("inf"), "2"])
def test_consequence_rejects_invalid_amounts(amount):
    provider = Provider(cap={"consequence_type": "reputation", "max_amount": 3})
    with pytest.raises(PolicyProviderError):
        enforce_consequence_cap(provider, consequence_type="reputation", proposed_amount=amount)


def test_consequence_fails_closed_when_policy_missing_or_malformed():
    with pytest.raises(PolicyProviderError):
        enforce_consequence_cap(None, consequence_type="reputation", proposed_amount=1)
    with pytest.raises(PolicyProviderError):
        enforce_consequence_cap(
            Provider(cap={"consequence_type": "reputation", "max_amount": "unlimited"}),
            consequence_type="reputation", proposed_amount=1,
        )


def test_testimony_coverage_never_promotes_partial_coverage():
    assert testimony_coverage_state(["a", "b"], ["a", "b"]) == "COMPLETE"
    assert testimony_coverage_state(["a", "b"], ["a", "b", "c"]) == "COMPLETE"
    assert testimony_coverage_state([], ["a"]) == "INCOMPLETE"
    assert testimony_coverage_state(["a", "b"], ["a"]) == "INCOMPLETE"
    assert testimony_coverage_state(["a", "b"], ["a", "a"]) == "INCOMPLETE"
    assert testimony_coverage_state(["a", "b"], None) == "INCOMPLETE"


def test_responsibility_requires_host_verification_for_all_four_elements():
    elements = {
        name: {"evidence_ref": "evidence:" + name, "verified": True}
        for name in ("knowledge", "authority", "capability", "intent")
    }
    verified = set(elements)
    assert responsibility_attribution_allowed(
        elements, verify_evidence=lambda name, ref: name in verified and ref == "evidence:" + name
    )
    verified.remove("intent")
    assert not responsibility_attribution_allowed(
        elements, verify_evidence=lambda name, ref: name in verified
    )
    assert not responsibility_attribution_allowed(elements, verify_evidence=None)
