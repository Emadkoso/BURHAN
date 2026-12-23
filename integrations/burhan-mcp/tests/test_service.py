import pytest

from burhan import PortableMemorySDK
from burhan.kae_evidence_kernel import EpistemicState
from burhan_mcp.service import MemoryService


def make_service(tmp_path, allow_writes=False, *, verifier=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    sdk = PortableMemorySDK(
        lambda messages: '{"response":"offline","tool_call":null}',
        agent_id="mcp-test-agent",
        storage_path=str(tmp_path / "memory.json"),
    )
    return MemoryService(
        sdk, allow_writes=allow_writes,
        kae_storage_path=str(tmp_path / "kae-ledger.json"),
        evidence_verifier=verifier,
    )


def test_writes_are_disabled_by_default(tmp_path):
    service = make_service(tmp_path, allow_writes=False)
    with pytest.raises(PermissionError):
        service.remember("project", "status", "active")
    with pytest.raises(PermissionError):
        service.correct("project", "status", "maintenance")
    with pytest.raises(PermissionError):
        service.kae_add_evidence("e1", "claim", "source-a", "claim text", scope=["lab"])
    assert service.recall()["memory_hits"] == 0


def test_remember_recall_and_history(tmp_path):
    service = make_service(tmp_path, allow_writes=True)
    saved = service.remember("project", "status", "active")
    assert saved["status"] == "recorded"

    result = service.recall("project", "status")
    assert result["memory_hits"] == 1
    assert result["facts"][0]["value"] == "active"

    corrected = service.correct("project", "status", "maintenance")
    assert corrected["status"] == "recorded"

    history = service.history("project", "status")
    assert history["facts"][0]["value"] == "maintenance"
    assert history["facts"][0]["history"][0]["value"] == "active"
    assert history["facts"][0]["history"][0]["status"] == "SUPERSEDED"


def test_untrusted_input_is_not_promoted(tmp_path):
    service = make_service(tmp_path)
    result = service.ingest_untrusted("The project is definitely active.")
    assert result["status"] == "not_promoted"
    assert result["stored_as_fact"] is False
    assert service.recall()["memory_hits"] == 0


def test_assess_compact_and_audit(tmp_path):
    service = make_service(tmp_path, allow_writes=True)
    service.remember("project", "status", "active")
    assessed = service.assess("project", "status")
    assert assessed["memory_hits"] == 1
    assert assessed["facts"][0]["mizan_accept"] is True
    compact = service.compact_context("project status")
    assert compact["estimated_chars"] > 0
    assert '"value":"active"' in compact["serialized"]
    assert compact["omitted_facts"] == 0
    audit = service.audit_html()
    assert audit["content_type"] == "text/html"
    assert "BURHAN Portable Memory Audit" in audit["html"]


def test_compaction_over_max_chars_fails_closed_without_silent_omission(tmp_path):
    service = make_service(tmp_path, allow_writes=True)
    for index in range(4):
        service.remember(
            f"project_{index}", "description",
            ("evidence-bearing value %d " % index) + ("x" * 120),
        )
    with pytest.raises(ValueError, match="exceeds max_chars"):
        service.compact_context(max_chars=128)


def test_kae_default_verifier_fails_closed_and_persists(tmp_path):
    service = make_service(tmp_path, allow_writes=True)
    added = service.kae_add_evidence(
        "e-unverified", "claim-1", "claimed-source", "Claim text",
        scope=["research"],
    )
    assert added["source_authenticated"] is False
    assert added["content_verified"] is False
    assert added["active"] is False
    assert added["claim_state"] == "UNKNOWN"
    assert service.kae_assess_claim("claim-1", ["research"])["state"] == "UNKNOWN"
    assert service.kae_verify_ledger()["valid"] is True

    restarted = make_service(tmp_path, allow_writes=True)
    assessed = restarted.kae_assess_claim("claim-1", ["research"])
    assert assessed["state"] == "UNKNOWN"
    assert assessed["evidence"][0]["evidence_id"] == "e-unverified"
    assert restarted.kae_verify_ledger()["event_count"] == 1


def test_kae_conflict_and_independence_require_host_verification(tmp_path):
    service = make_service(
        tmp_path, allow_writes=True,
        verifier=lambda item: (True, True),
    )
    service.kae_add_evidence(
        "support-a", "claim-2", "source-a", "claim supported",
        polarity="support", scope=["lab"],
    )
    service.kae_add_evidence(
        "refute-b", "claim-2", "source-b", "claim refuted",
        polarity="refute", scope=["lab"],
    )
    assert service.kae_assess_claim("claim-2", ["lab"])["state"] == "CONFLICT"
    assert service.kae_assess_claim("claim-2", ["lab"])["admissible"] is False

    independent = make_service(
        tmp_path / "independent", allow_writes=True,
        verifier=lambda item: (True, True),
    )
    independent.kae_add_evidence(
        "support-1", "claim-3", "root-a", "first independent support",
        scope=["lab"],
    )
    independent.kae_add_evidence(
        "support-2", "claim-3", "root-b", "second independent support",
        scope=["lab"],
    )
    assert independent.kae_assess_claim("claim-3", ["lab"])["has_independent_supports"] is True


def test_kae_shared_origin_is_not_independent(tmp_path):
    service = make_service(
        tmp_path, allow_writes=True,
        verifier=lambda item: (True, True),
    )
    service.kae_add_evidence(
        "origin", "origin-claim", "root", "original source",
        scope=["lab"],
    )
    service.kae_add_evidence(
        "copy-a", "target", "publisher-a", "copy A",
        scope=["lab"], derived_from=["origin"],
    )
    service.kae_add_evidence(
        "copy-b", "target", "publisher-b", "copy B",
        scope=["lab"], derived_from=["origin"],
    )
    assert service.kae_assess_claim("target", ["lab"])["has_independent_supports"] is False
