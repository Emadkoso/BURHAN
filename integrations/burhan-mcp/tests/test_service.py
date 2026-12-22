import pytest

from burhan import PortableMemorySDK
from burhan_mcp.service import MemoryService


def make_service(tmp_path, allow_writes=False):
    sdk = PortableMemorySDK(
        lambda messages: '{"response":"offline","tool_call":null}',
        agent_id="mcp-test-agent",
        storage_path=str(tmp_path / "memory.json"),
    )
    return MemoryService(sdk, allow_writes=allow_writes)


def test_writes_are_disabled_by_default(tmp_path):
    service = make_service(tmp_path, allow_writes=False)
    with pytest.raises(PermissionError):
        service.remember("project", "status", "active")
    with pytest.raises(PermissionError):
        service.correct("project", "status", "maintenance")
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


def test_verify_compact_and_audit(tmp_path):
    service = make_service(tmp_path, allow_writes=True)
    service.remember("project", "status", "active")

    verified = service.verify("project", "status")
    assert verified["memory_hits"] == 1
    assert verified["facts"][0]["mizan_accept"] is True

    # Regression: SDK query normalization turns "status" into "statu".
    # MCP avoids the unsafe query hint until the core fix is separately approved.
    compact = service.compact_context("project status")
    assert compact["estimated_chars"] > 0
    assert '"value":"active"' in compact["serialized"], {"verified": verified, "compact": compact}
    assert compact["omitted_facts"] == 0

    audit = service.audit_html()
    assert audit["content_type"] == "text/html"
    assert "BURHAN Portable Memory Audit" in audit["html"]


def test_compaction_over_max_chars_fails_closed_without_silent_omission(tmp_path):
    service = make_service(tmp_path, allow_writes=True)
    for index in range(4):
        result = service.remember(
            f"project_{index}",
            "description",
            ("evidence-bearing value %d " % index) + ("x" * 120),
        )
        assert result["status"] == "recorded"

    # The compacted representation cannot fit in 128 characters. The adapter
    # must preserve the SDK's explicit overflow failure rather than silently
    # truncating or dropping accepted facts.
    with pytest.raises(ValueError, match="exceeds max_chars"):
        service.compact_context(max_chars=128)
