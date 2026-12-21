import json

from burhan.portable_memory import PortableMemorySDK
from burhan.kae_evidence_kernel import (
    KnowledgeAccountabilityKernel,
    Polarity,
    EpistemicState,
)


class FakeModel:
    def __call__(self, messages):
        return json.dumps({"response": "offline-ok", "tool_call": None})


SCOPE = {"offline-test"}


def test_burhan_correction_and_kae_dependency_re_evaluation(tmp_path):
    sdk = PortableMemorySDK(
        FakeModel(),
        agent_id="offline-integration-agent",
        storage_path=str(tmp_path / "memory.json"),
    )

    assert sdk.remember("facility", "mode", "active")["status"] == "recorded"

    kae = KnowledgeAccountabilityKernel()
    kae.add_evidence(
        "e1", "active", "source1",
        source_authenticated=True, content_verified=True, scope=SCOPE,
    )
    kae.add_justification(
        "j1", "active", evidence_ids=["e1"],
        rule_id="initial", scope=SCOPE,
    )
    kae.add_justification(
        "j2", "accepting",
        premises=["active"], rule_id="dependent", scope=SCOPE,
    )

    assert kae.state("accepting", scope=SCOPE) is EpistemicState.SUPPORTED

    kae.add_evidence(
        "e2", "active", "source2",
        polarity=Polarity.REFUTE,
        source_authenticated=True, content_verified=True, scope=SCOPE,
    )
    kae.add_justification(
        "j3", "active", evidence_ids=["e2"],
        polarity=Polarity.REFUTE,
        rule_id="contradiction", scope=SCOPE,
    )

    assert kae.state("active", scope=SCOPE) is EpistemicState.CONFLICT

    sdk.remember("facility", "mode", "maintenance", update=True)
    recalled = sdk.recall("facility", "mode", include_history=True)
    assert recalled["facts"][0]["value"] == "maintenance"
    assert recalled["facts"][0]["history"][0]["value"] == "active"

    kae.revoke_evidence("e1", reason="superseded")
    assert kae.state("active", scope=SCOPE) is EpistemicState.REFUTED
    assert kae.state("accepting", scope=SCOPE) is EpistemicState.UNKNOWN

    kae.add_evidence(
        "e3", "maintenance", "burhan-correction",
        source_authenticated=True, content_verified=True, scope=SCOPE,
    )
    kae.add_justification(
        "j4", "maintenance", evidence_ids=["e3"],
        rule_id="correction", scope=SCOPE,
    )
    kae.add_justification(
        "j5", "not-accepting",
        premises=["maintenance"], rule_id="maintenance", scope=SCOPE,
    )

    assert kae.state("maintenance", scope=SCOPE) is EpistemicState.SUPPORTED
    assert kae.state("not-accepting", scope=SCOPE) is EpistemicState.SUPPORTED

    restored = KnowledgeAccountabilityKernel.from_json(kae.to_json())
    assert restored.verify_ledger()
    assert restored.state("accepting", scope=SCOPE) is EpistemicState.UNKNOWN
    assert restored.state("not-accepting", scope=SCOPE) is EpistemicState.SUPPORTED
