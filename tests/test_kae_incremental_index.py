"""Differential tests for KAE's incremental materialized event indexes."""

from burhan.kae_evidence_kernel import (
    EpistemicState,
    KnowledgeAccountabilityKernel,
    Polarity,
)


def assert_incremental_state_matches_replay(kernel):
    restored = KnowledgeAccountabilityKernel.from_json(kernel.to_json())
    assert kernel.evidence == restored.evidence
    assert kernel.justifications == restored.justifications
    assert kernel._revoked_evidence == restored._revoked_evidence
    assert kernel._revoked_sources == restored._revoked_sources
    assert kernel._withdrawn_justifications == restored._withdrawn_justifications
    assert kernel._attacks == restored._attacks
    assert kernel._withdrawn_attacks == restored._withdrawn_attacks
    assert kernel._invalidated_assumption_roots == restored._invalidated_assumption_roots
    assert kernel.evaluate() == restored.evaluate()
    assert kernel.verify_ledger()
    assert restored.verify_ledger()


def test_incremental_indexes_match_full_replay_after_every_event():
    kernel = KnowledgeAccountabilityKernel()

    operations = [
        lambda: kernel.add_evidence(
            "root", "claim", "origin",
            source_authenticated=True, content_verified=True,
            scope={"lab"}, assumption_roots={"assumption-1"},
        ),
        lambda: kernel.add_evidence(
            "derived", "claim", "publisher",
            source_authenticated=True, content_verified=True,
            scope={"lab"}, derived_from=("root",),
        ),
        lambda: kernel.add_evidence(
            "challenge", "challenge-claim", "reviewer",
            polarity=Polarity.REFUTE,
            source_authenticated=True, content_verified=True,
            scope={"lab"},
        ),
        lambda: kernel.add_justification(
            "derived-path", "derived-claim",
            premises=("claim",), rule_id="derive", scope={"lab"},
        ),
        lambda: kernel.attack_justification(
            "attack", "challenge", "derived-path", reason="test undercut",
        ),
        lambda: kernel.withdraw_attack("attack", reason="challenge withdrawn"),
        lambda: kernel.withdraw_justification("derived-path", reason="rule retired"),
        lambda: kernel.revoke_evidence("derived", reason="derived item withdrawn"),
        lambda: kernel.revoke_source("origin", reason="origin withdrawn"),
        lambda: kernel.invalidate_assumption_root(
            "assumption-1", reason="assumption invalidated",
        ),
    ]

    for operation in operations:
        operation()
        assert_incremental_state_matches_replay(kernel)


def test_normal_appends_do_not_rebuild_the_historical_index(monkeypatch):
    kernel = KnowledgeAccountabilityKernel()

    def fail_if_rebuilt():
        raise AssertionError("normal append must not replay the complete ledger")

    monkeypatch.setattr(kernel, "_rebuild_indexes", fail_if_rebuilt)

    kernel.add_evidence(
        "e1", "claim", "source",
        source_authenticated=True, content_verified=True, scope={"lab"},
    )
    kernel.add_evidence(
        "e2", "claim", "source-2",
        source_authenticated=True, content_verified=True, scope={"lab"},
    )
    kernel.revoke_evidence("e1", reason="test")
    kernel.revoke_source("source-2", reason="test")

    assert kernel.state("claim") is EpistemicState.UNKNOWN
    assert len(kernel.events) == 4


def test_restoration_rebuilds_the_same_indexes_and_preserves_fail_closed_states():
    kernel = KnowledgeAccountabilityKernel()
    kernel.add_evidence(
        "support", "claim", "source-a",
        source_authenticated=True, content_verified=True, scope={"lab"},
    )
    kernel.add_evidence(
        "refute", "claim", "source-b", polarity=Polarity.REFUTE,
        source_authenticated=True, content_verified=True, scope={"lab"},
    )
    assert kernel.state("claim") is EpistemicState.CONFLICT

    restored = KnowledgeAccountabilityKernel.from_json(kernel.to_json())
    assert_incremental_state_matches_replay(restored)
    assert restored.state("claim") is EpistemicState.CONFLICT



def test_evaluation_cache_is_reused_as_an_immutable_snapshot_and_invalidated_by_writes():
    kernel = KnowledgeAccountabilityKernel()
    kernel.add_evidence(
        "e1", "claim", "source",
        source_authenticated=True, content_verified=True, scope={"lab"},
    )

    first = kernel.evaluate()
    second = kernel.evaluate()
    assert first is second
    assert second.states["claim"] is EpistemicState.SUPPORTED
    try:
        second.states["claim"] = EpistemicState.UNKNOWN
        raise AssertionError("cached evaluation mappings must be immutable")
    except TypeError:
        pass

    kernel.revoke_source("source", reason="source withdrawn")
    third = kernel.evaluate()
    assert third is not first
    assert kernel.state("claim") is EpistemicState.UNKNOWN
