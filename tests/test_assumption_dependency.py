from burhan.kae_evidence_kernel import KnowledgeAccountabilityKernel, Polarity, EpistemicState


def add(
    kernel, evidence_id, claim_id, source_id, roots, *,
    signer=None, parents=(), issuer_entity_id=None, issuer_entity_verified=False,
):
    kernel.add_evidence(
        evidence_id, claim_id, source_id,
        polarity=Polarity.SUPPORT,
        source_authenticated=True,
        content_verified=True,
        scope={"project:BURHAN"},
        derived_from=parents,
        assumption_roots=roots,
        issuer_key_id=signer or source_id,
        issuer_entity_id=issuer_entity_id,
        issuer_entity_verified=issuer_entity_verified,
    )


def test_common_cause_different_sources_and_signers_is_conditional():
    kernel = KnowledgeAccountabilityKernel()
    add(
        kernel, "e1", "claim", "source-1", {"model-assumption-A"},
        signer="key-1", issuer_entity_id="org-A", issuer_entity_verified=True,
    )
    add(
        kernel, "e2", "claim", "source-2", {"model-assumption-A"},
        signer="key-2", issuer_entity_id="org-B", issuer_entity_verified=True,
    )

    assurance = kernel.assess_assurance("claim", scope={"project:BURHAN"})
    assert kernel.has_independent_supports("claim", scope={"project:BURHAN"}) is True
    assert assurance == {
        "signer_independence": True,
        "evidence_independence": True,
        "assumption_independence": "SHARED_ASSUMPTION",
        "assurance_status": "CONDITIONALLY_VERIFIED",
    }


def test_independent_signers_evidence_and_assumptions_are_verified():
    kernel = KnowledgeAccountabilityKernel()
    add(
        kernel, "e1", "claim", "source-1", {"assumption-A"},
        signer="key-1", issuer_entity_id="org-A", issuer_entity_verified=True,
    )
    add(
        kernel, "e2", "claim", "source-2", {"assumption-B"},
        signer="key-2", issuer_entity_id="org-B", issuer_entity_verified=True,
    )

    assurance = kernel.assess_assurance("claim", scope={"project:BURHAN"})
    assert assurance["signer_independence"] is True
    assert assurance["evidence_independence"] is True
    assert assurance["assumption_independence"] == "INDEPENDENT_WITHIN_MODEL"
    assert assurance["assurance_status"] == "VERIFIED"


def test_missing_assumption_roots_fail_closed_to_unknown():
    kernel = KnowledgeAccountabilityKernel()
    add(kernel, "e1", "claim", "source-1", None, signer="key-1")
    add(kernel, "e2", "claim", "source-2", None, signer="key-2")

    assurance = kernel.assess_assurance("claim", scope={"project:BURHAN"})
    assert assurance["assumption_independence"] == "UNKNOWN"
    assert assurance["assurance_status"] == "UNKNOWN"


def test_indirect_derivation_inherits_union_of_parent_assumption_roots():
    kernel = KnowledgeAccountabilityKernel()
    add(kernel, "root-1", "premise-1", "source-1", {"assumption-A"}, signer="key-1")
    add(kernel, "root-2", "premise-2", "source-2", {"assumption-B"}, signer="key-2")
    kernel.add_evidence(
        "derived", "claim", "derived-source",
        source_authenticated=True, content_verified=True,
        scope={"project:BURHAN"}, derived_from=("root-1", "root-2"),
        issuer_key_id="derived-key",
    )

    assert kernel.assumption_roots_for("derived") == frozenset({"assumption-A", "assumption-B"})


def test_invalidating_assumption_root_only_disables_affected_evidence():
    kernel = KnowledgeAccountabilityKernel()
    add(kernel, "affected", "claim-A", "source-A", {"root-A"}, signer="key-A")
    add(kernel, "unaffected", "claim-B", "source-B", {"root-B"}, signer="key-B")

    kernel.invalidate_assumption_root("root-A", reason="assumption disproved")

    assert kernel.state("claim-A", scope={"project:BURHAN"}) is EpistemicState.UNKNOWN
    assert kernel.state("claim-B", scope={"project:BURHAN"}) is EpistemicState.SUPPORTED
    assert kernel.assess_assurance("claim-A")["assurance_status"] == "INVALIDATED"
    assert kernel.verify_ledger() is True
    assert any(event.kind == "assumption_root_invalidated" for event in kernel.events)


def test_legacy_v1_style_evidence_keeps_epistemic_state_but_assurance_unknown():
    kernel = KnowledgeAccountabilityKernel()
    add(kernel, "legacy-1", "legacy-claim", "legacy-source-1", None, signer="legacy-key-1")
    assert kernel.state("legacy-claim", scope={"project:BURHAN"}) is EpistemicState.SUPPORTED
    assert kernel.assess_assurance("legacy-claim")["assurance_status"] == "UNKNOWN"

def test_different_keys_without_verified_entity_identity_remain_unknown():
    kernel = KnowledgeAccountabilityKernel()
    add(kernel, "e1", "claim", "source-1", {"assumption-A"}, signer="key-1")
    add(kernel, "e2", "claim", "source-2", {"assumption-B"}, signer="key-2")

    assurance = kernel.assess_assurance("claim", scope={"project:BURHAN"})
    assert assurance["signer_independence"] is None
    assert assurance["evidence_independence"] is True
    assert assurance["assurance_status"] == "UNKNOWN"


def test_multiple_keys_bound_to_the_same_verified_entity_are_not_independent():
    kernel = KnowledgeAccountabilityKernel()
    add(
        kernel, "e1", "claim", "source-1", {"assumption-A"},
        signer="key-1", issuer_entity_id="org-A", issuer_entity_verified=True,
    )
    add(
        kernel, "e2", "claim", "source-2", {"assumption-A"},
        signer="key-2", issuer_entity_id="org-A", issuer_entity_verified=True,
    )

    assurance = kernel.assess_assurance("claim", scope={"project:BURHAN"})
    assert assurance["signer_independence"] is False
    assert assurance["evidence_independence"] is True
    assert assurance["assumption_independence"] == "SHARED_ASSUMPTION"
    # Shared assumptions cannot compensate for a known single issuer.
    assert assurance["assurance_status"] == "UNKNOWN"


def test_assumption_invalidation_is_limited_to_requested_scope():
    kernel = KnowledgeAccountabilityKernel()
    add(
        kernel, "in-scope", "claim", "source-A", {"root-A"},
        issuer_entity_id="org-A", issuer_entity_verified=True,
    )
    kernel.add_evidence(
        "other-scope", "claim", "source-B",
        source_authenticated=True, content_verified=True,
        scope={"project:OTHER"}, assumption_roots={"root-B"},
        issuer_entity_id="org-B", issuer_entity_verified=True,
    )
    kernel.invalidate_assumption_root("root-A", reason="root disproved")

    assert kernel.assess_assurance(
        "claim", scope={"project:OTHER"}
    )["assurance_status"] == "UNKNOWN"
    assert kernel.assess_assurance(
        "claim", scope={"project:BURHAN"}
    )["assurance_status"] == "INVALIDATED"


def test_invalidated_refutation_does_not_invalidate_support_assurance():
    kernel = KnowledgeAccountabilityKernel()
    add(kernel, "support", "claim", "source-support", {"root-support"})
    kernel.add_evidence(
        "refutation", "claim", "source-refute",
        polarity=Polarity.REFUTE,
        source_authenticated=True, content_verified=True,
        scope={"project:BURHAN"}, assumption_roots={"root-refute"},
    )
    kernel.invalidate_assumption_root("root-refute", reason="refuting assumption disproved")

    assurance = kernel.assess_assurance("claim", scope={"project:BURHAN"})
    assert assurance["assurance_status"] == "UNKNOWN"

