import json

import pytest

from burhan.kae_evidence_kernel import (
    EpistemicState,
    KnowledgeAccountabilityKernel,
    LedgerIntegrityError,
    Polarity,
    ProvenanceLimitError,
)


def ev(kernel, evidence_id, claim_id, source_id, **kwargs):
    defaults = dict(source_authenticated=True, content_verified=True, scope={"lab"})
    defaults.update(kwargs)
    kernel.add_evidence(evidence_id, claim_id, source_id, **defaults)


def test_unknown_is_not_created_from_unverified_or_unauthenticated_evidence():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "e1", "claim", "source-A", content_verified=False)
    ev(kernel, "e2", "claim", "source-B", source_authenticated=False)
    assert kernel.state("claim") is EpistemicState.UNKNOWN
    assert kernel.evaluate().active_evidence == frozenset()


def test_two_independent_support_paths_and_selective_revocation():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "a", "claim", "source-A")
    ev(kernel, "b", "claim", "source-B")
    assert kernel.state("claim") is EpistemicState.SUPPORTED
    assert kernel.has_independent_supports("claim")
    assert {frozenset({"source-A"}), frozenset({"source-B"})} == set(kernel.provenance("claim"))
    kernel.revoke_source("source-A", reason="source integrity withdrawn")
    assert kernel.state("claim") is EpistemicState.SUPPORTED
    assert kernel.provenance("claim") == (frozenset({"source-B"}),)


def test_shared_root_is_not_misreported_as_independent_support():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "root", "root-claim", "origin")
    ev(kernel, "copy-1", "target", "publisher-1", derived_from=("root",))
    ev(kernel, "copy-2", "target", "publisher-2", derived_from=("root",))
    assert kernel.state("target") is EpistemicState.SUPPORTED
    assert kernel.provenance("target") == (frozenset({"origin"}),)
    assert not kernel.has_independent_supports("target")
    kernel.revoke_source("origin", reason="root withdrawn")
    assert kernel.state("target") is EpistemicState.UNKNOWN


def test_and_within_justification_or_between_justifications():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "a", "A", "source-A")
    ev(kernel, "b", "B", "source-B")
    ev(kernel, "c", "C", "source-C")
    kernel.add_justification(
        "J1", "X", premises=("A", "B"), rule_id="and-rule", scope={"lab"}
    )
    kernel.add_justification(
        "J2", "X", premises=("C",), rule_id="alternative-rule", scope={"lab"}
    )
    assert kernel.state("X") is EpistemicState.SUPPORTED
    assert set(kernel.provenance("X")) == {
        frozenset({"source-A", "source-B"}), frozenset({"source-C"})
    }
    kernel.revoke_source("source-A", reason="A withdrawn")
    assert kernel.state("X") is EpistemicState.SUPPORTED
    assert kernel.provenance("X") == (frozenset({"source-C"}),)


def test_ungrounded_self_cycle_and_mutual_cycle_do_not_bootstrap():
    kernel = KnowledgeAccountabilityKernel()
    kernel.add_justification("self", "A", premises=("A",), rule_id="identity", scope={"lab"})
    kernel.add_justification("ab", "A", premises=("B",), rule_id="r1", scope={"lab"})
    kernel.add_justification("ba", "B", premises=("A",), rule_id="r2", scope={"lab"})
    assert kernel.state("A") is EpistemicState.UNKNOWN
    assert kernel.state("B") is EpistemicState.UNKNOWN
    ev(kernel, "seed", "A", "independent-seed")
    assert kernel.state("A") is EpistemicState.SUPPORTED
    assert kernel.state("B") is EpistemicState.SUPPORTED
    assert kernel.provenance("B") == (frozenset({"independent-seed"}),)


def test_four_valued_conflict_is_preserved_and_not_collapsed():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "yes", "claim", "source-yes", polarity=Polarity.SUPPORT)
    ev(kernel, "no", "claim", "source-no", polarity=Polarity.REFUTE)
    assert kernel.state("claim") is EpistemicState.CONFLICT
    assert not kernel.is_admissible("claim")
    assert kernel.provenance("claim", polarity=Polarity.SUPPORT) == (frozenset({"source-yes"}),)
    assert kernel.provenance("claim", polarity=Polarity.REFUTE) == (frozenset({"source-no"}),)


def test_authenticated_testimony_without_content_verification_is_not_support():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "witness", "claim", "witness-1", content_verified=False)
    assert kernel.state("claim") is EpistemicState.UNKNOWN


def test_evidence_backed_undercut_disables_only_one_justification_path():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "a", "claim", "source-A")
    ev(kernel, "b", "claim", "source-B")
    kernel.add_justification(
        "path-A", "derived", premises=("claim",), rule_id="rule-A", scope={"lab"}
    )
    kernel.add_justification(
        "path-B", "derived", evidence_ids=("b",), rule_id="rule-B", scope={"lab"}
    )
    ev(kernel, "attack-e", "attack-record", "reviewer", polarity=Polarity.REFUTE)
    kernel.attack_justification("attack-1", "attack-e", "path-A", reason="rule A invalid")
    assert kernel.state("derived") is EpistemicState.SUPPORTED
    assert kernel.provenance("derived") == (frozenset({"source-B"}),)
    kernel.revoke_source("reviewer", reason="challenge source discredited")
    assert kernel.state("derived") is EpistemicState.SUPPORTED
    assert set(kernel.provenance("derived")) == {
        frozenset({"source-A"}), frozenset({"source-B"})
    }


def test_scope_does_not_expand_beyond_evidence():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "local", "local-claim", "source", scope={"lab"})
    kernel.add_justification(
        "global-derivation", "global-claim", premises=("local-claim",),
        rule_id="expand-scope", scope={"lab", "world"}
    )
    assert kernel.state("global-claim") is EpistemicState.UNKNOWN


def test_source_revocation_recomputes_dependents_but_preserves_alternative_path():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "root-A", "A", "source-A")
    ev(kernel, "root-B", "A", "source-B")
    kernel.add_justification("child-j", "child", premises=("A",), rule_id="derive", scope={"lab"})
    assert kernel.state("child") is EpistemicState.SUPPORTED
    kernel.revoke_source("source-A", reason="invalid source")
    assert kernel.state("child") is EpistemicState.SUPPORTED
    kernel.revoke_source("source-B", reason="second source invalid")
    assert kernel.state("child") is EpistemicState.UNKNOWN


def test_revision_is_append_only_and_round_trips():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "e1", "claim", "source-A")
    kernel.revoke_evidence("e1", reason="retracted")
    assert kernel.state("claim") is EpistemicState.UNKNOWN
    assert kernel.verify_ledger()
    restored = KnowledgeAccountabilityKernel.from_json(kernel.to_json())
    assert restored.verify_ledger()
    assert restored.state("claim") is EpistemicState.UNKNOWN
    assert len(restored.events) == 2
    assert restored.events[0].event_hash != restored.events[1].event_hash


def test_tampered_event_log_is_rejected():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "e1", "claim", "source-A")
    raw = json.loads(kernel.to_json())
    raw[0]["payload_json"] = raw[0]["payload_json"].replace("source-A", "source-Z")
    with pytest.raises(LedgerIntegrityError):
        KnowledgeAccountabilityKernel.from_json(json.dumps(raw))


def test_provenance_limit_fails_closed_without_silent_truncation():
    kernel = KnowledgeAccountabilityKernel(max_paths=1)
    ev(kernel, "a", "claim", "source-A")
    ev(kernel, "b", "claim", "source-B")
    with pytest.raises(ProvenanceLimitError):
        kernel.evaluate()


def test_repetition_of_same_root_does_not_create_independence():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "e1", "claim", "same-source")
    ev(kernel, "e2", "claim", "same-source")
    assert kernel.state("claim") is EpistemicState.SUPPORTED
    assert kernel.provenance("claim") == (frozenset({"same-source"}),)
    assert not kernel.has_independent_supports("claim")


def test_and_path_requires_every_premise_before_it_can_be_derived():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "a", "A", "source-A")
    kernel.add_justification("and", "C", premises=("A", "B"), rule_id="and", scope={"lab"})
    assert kernel.state("C") is EpistemicState.UNKNOWN
    ev(kernel, "b", "B", "source-B")
    assert kernel.state("C") is EpistemicState.SUPPORTED
    assert kernel.provenance("C") == (frozenset({"source-A", "source-B"}),)


def test_revoking_any_parent_invalidates_derived_evidence():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "parent-1", "P1", "origin-1")
    ev(kernel, "parent-2", "P2", "origin-2")
    ev(kernel, "derived", "C", "publisher", derived_from=("parent-1", "parent-2"))
    assert kernel.state("C") is EpistemicState.SUPPORTED
    kernel.revoke_source("origin-1", reason="parent revoked")
    assert kernel.state("C") is EpistemicState.UNKNOWN


def test_withdrawing_an_attack_reinstates_the_original_path():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "base", "A", "source-A")
    kernel.add_justification("j", "B", premises=("A",), rule_id="r", scope={"lab"})
    ev(kernel, "challenge", "challenge-record", "reviewer", polarity=Polarity.REFUTE)
    kernel.attack_justification("attack", "challenge", "j", reason="undercut")
    assert kernel.state("B") is EpistemicState.UNKNOWN
    kernel.withdraw_attack("attack", reason="challenge withdrawn")
    assert kernel.state("B") is EpistemicState.SUPPORTED


def test_history_for_claim_includes_justification_withdrawal():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "e", "A", "source-A")
    kernel.add_justification("j", "B", premises=("A",), rule_id="r", scope={"lab"})
    kernel.withdraw_justification("j", reason="rule superseded")
    assert len(kernel.history_for_claim("B")) == 2


def test_narrow_attack_cannot_invalidate_a_broader_scope_path():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "support", "A", "source-A", scope={"lab", "world"})
    kernel.add_justification(
        "broad-path", "B", premises=("A",), rule_id="broad-rule", scope={"lab", "world"}
    )
    ev(kernel, "narrow-challenge", "challenge", "reviewer", polarity=Polarity.REFUTE, scope={"lab"})
    with pytest.raises(ValueError, match="scope must cover"):
        kernel.attack_justification("bad-attack", "narrow-challenge", "broad-path", reason="too narrow")
    assert kernel.is_admissible("B")


def test_scope_specific_query_does_not_promote_narrow_evidence():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "local", "claim", "local-source", scope={"lab"})
    assert kernel.state("claim") is EpistemicState.SUPPORTED
    assert kernel.state("claim", scope={"lab"}) is EpistemicState.SUPPORTED
    assert kernel.state("claim", scope={"world"}) is EpistemicState.UNKNOWN
    assert kernel.is_admissible("claim", scope={"lab"})
    assert not kernel.is_admissible("claim", scope={"world"})
    assert kernel.provenance("claim", scope={"world"}) == ()


def test_justification_cannot_launder_refutation_evidence_into_support():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "counter", "counter-claim", "counter-source", polarity=Polarity.REFUTE)
    with pytest.raises(ValueError, match="polarity must match"):
        kernel.add_justification(
            "launder", "target-claim", evidence_ids=("counter",),
            polarity=Polarity.SUPPORT, rule_id="invalid-laundering", scope={"lab"},
        )


def test_deserializer_rejects_truthy_non_boolean_verifier_fields_even_with_recomputed_hash():
    from hashlib import sha256

    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "e1", "claim", "source-A")
    data = json.loads(kernel.to_json())
    payload = json.loads(data[0]["payload_json"])
    payload["source_authenticated"] = "false"
    payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    previous = "0" * 64
    event_hash = sha256(f"1\nevidence_added\n{payload_json}\n{previous}".encode()).hexdigest()
    data[0]["payload_json"] = payload_json
    data[0]["event_hash"] = event_hash
    with pytest.raises(LedgerIntegrityError, match="JSON booleans"):
        KnowledgeAccountabilityKernel.from_json(json.dumps(data))


def test_independence_is_not_claimed_for_paths_in_disjoint_scopes():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "lab", "claim", "source-lab", scope={"lab"})
    ev(kernel, "world", "claim", "source-world", scope={"world"})
    assert kernel.state("claim") is EpistemicState.SUPPORTED
    assert not kernel.has_independent_supports("claim")
    assert not kernel.has_independent_supports("claim", scope={"lab"})


def test_independence_is_claimed_only_in_a_shared_supported_scope():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "broad", "claim", "source-broad", scope={"lab", "world"})
    ev(kernel, "local", "claim", "source-local", scope={"lab"})
    assert kernel.has_independent_supports("claim")
    assert kernel.has_independent_supports("claim", scope={"lab"})
    assert not kernel.has_independent_supports("claim", scope={"world"})



def test_verified_issuer_independence_counts_entities_not_keys_or_sources():
    kernel = KnowledgeAccountabilityKernel()
    for evidence_id, source_id, entity_id in (
        ("e1", "source-1", "org-A"),
        ("e2", "source-2", "org-A"),
        ("e3", "source-3", "org-B"),
    ):
        ev(
            kernel, evidence_id, "entity-claim", source_id,
            issuer_key_id=f"key-{evidence_id}",
            issuer_entity_id=entity_id,
            issuer_entity_verified=True,
            assumption_roots={f"assumption-{evidence_id}"},
        )
    assurance = kernel.assess_assurance("entity-claim")
    assert assurance["signer_independence"] is True
    assert assurance["assurance_status"] == "VERIFIED"


def test_same_verified_issuer_entity_is_not_independent_despite_distinct_keys():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "e1", "same-org", "source-1", issuer_key_id="key-1",
       issuer_entity_id="org-A", issuer_entity_verified=True, assumption_roots={"root-1"})
    ev(kernel, "e2", "same-org", "source-2", issuer_key_id="key-2",
       issuer_entity_id="org-A", issuer_entity_verified=True, assumption_roots={"root-2"})
    assurance = kernel.assess_assurance("same-org")
    assert assurance["signer_independence"] is False
    assert assurance["assurance_status"] == "UNKNOWN"


def test_direct_kernel_evidence_without_verified_entity_identity_stays_unknown():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "e1", "direct-api", "source-1", issuer_key_id="key-1",
       issuer_entity_id="org-A", assumption_roots={"root-1"})
    ev(kernel, "e2", "direct-api", "source-2", issuer_key_id="key-2",
       issuer_entity_id="org-B", assumption_roots={"root-2"})
    assurance = kernel.assess_assurance("direct-api")
    assert assurance["signer_independence"] is None
    assert assurance["assurance_status"] == "UNKNOWN"


def test_legacy_ledger_events_without_issuer_entity_fields_replay_as_unverified():
    from hashlib import sha256

    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "legacy-e", "legacy-claim", "legacy-source", issuer_key_id="legacy-key")
    data = json.loads(kernel.to_json())
    payload = json.loads(data[0]["payload_json"])
    payload.pop("issuer_entity_id", None)
    payload.pop("issuer_entity_verified", None)
    payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    previous = "0" * 64
    event_hash = sha256(f"1\nevidence_added\n{payload_json}\n{previous}".encode()).hexdigest()
    data[0]["payload_json"] = payload_json
    data[0]["event_hash"] = event_hash
    restored = KnowledgeAccountabilityKernel.from_json(json.dumps(data))
    assert restored.verify_ledger()
    item = restored.evidence["legacy-e"]
    assert item.issuer_entity_id is None
    assert item.issuer_entity_verified is False


def test_two_known_entities_remain_independent_even_if_another_item_has_no_verified_entity():
    kernel = KnowledgeAccountabilityKernel()
    ev(kernel, "e1", "mixed-identity", "source-1", issuer_entity_id="org-A",
       issuer_entity_verified=True, assumption_roots={"root-1"})
    ev(kernel, "e2", "mixed-identity", "source-2", issuer_entity_id="org-B",
       issuer_entity_verified=True, assumption_roots={"root-2"})
    ev(kernel, "e3", "mixed-identity", "source-3", issuer_entity_id="unverified-org",
       issuer_entity_verified=False, assumption_roots={"root-3"})
    assert kernel.assess_assurance("mixed-identity")["signer_independence"] is True
