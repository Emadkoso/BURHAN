from burhan.knowledge_accountability import (
    AssumptionBasedTMS,
    EpistemicStatus,
    KnowledgeAccountabilityEngine,
    TruthMaintenanceSystem,
)


def trusted_engine():
    trusted_ids = {"sensor:s1", "sensor:s2", "trusted:w1", "proof:checked", "proof:unchecked"}
    return KnowledgeAccountabilityEngine(
        source_verifier=lambda source_id, source_type, claim_id: source_id in trusted_ids
    )


def test_model_output_cannot_be_promoted_by_derivation_or_repetition():
    kae = trusted_engine()
    root = kae.admit_source(
        "h", "unverified claim", source_id="m1", source_type="model_output",
        scope={"test"},
    )
    assert root.status == EpistemicStatus.HYPOTHESIZED
    for index in range(5):
        result = kae.derive(
            "derived-%d" % index, "derived", ["h"],
            justification_kind="logical_rule", scope={"test"},
        )
        assert result.status == EpistemicStatus.UNKNOWN
    assert not kae.is_admissible("h")


def test_attestation_is_not_formal_proof_and_proof_requires_checker():
    kae = trusted_engine()
    attested = kae.admit_source(
        "a", "witness statement", source_id="trusted:w1", source_type="testimony",
        scope={"case"},
    )
    assert attested.status == EpistemicStatus.ATTESTED
    no_checker = kae.admit_source(
        "p", "theorem", source_id="proof:unchecked", source_type="formal_proof",
        scope={"math"},
    )
    assert no_checker.status == EpistemicStatus.UNKNOWN
    checked = kae.admit_source(
        "p2", "theorem", source_id="proof:checked", source_type="formal_proof",
        scope={"math"}, proof_checker=lambda _: True,
    )
    assert checked.status == EpistemicStatus.PROVED
    def broken_checker(_):
        raise RuntimeError("proof service unavailable")

    failed_checker = kae.admit_source(
        "p3", "theorem", source_id="proof:checked", source_type="formal_proof",
        scope={"math"}, proof_checker=broken_checker,
    )
    assert failed_checker.status == EpistemicStatus.UNKNOWN


def test_scope_cannot_expand_beyond_dependencies():
    kae = trusted_engine()
    kae.admit_source(
        "lab", "lab-only observation", source_id="sensor:s1",
        source_type="direct_observation", scope={"lab"},
    )
    result = kae.derive(
        "global", "global claim", ["lab"],
        justification_kind="logical_rule", scope={"lab", "global"},
    )
    assert result.status == EpistemicStatus.UNKNOWN
    assert result.reason == "scope_exceeds_dependency"


def test_invalidation_cascades_but_preserves_unrelated_claims_and_history():
    kae = trusted_engine()
    kae.admit_source(
        "root", "root", source_id="sensor:s1", source_type="direct_observation",
        scope={"x"},
    )
    kae.derive("child", "child", ["root"], justification_kind="logical_rule", scope={"x"})
    kae.derive("leaf", "leaf", ["child"], justification_kind="logical_rule", scope={"x"})
    kae.admit_source(
        "other", "other", source_id="sensor:s2", source_type="direct_observation",
        scope={"x"},
    )
    kae.derive("other-child", "other child", ["other"], justification_kind="logical_rule", scope={"x"})
    invalidated = kae.invalidate("root")
    assert set(invalidated) == {"root", "child", "leaf"}
    assert all(kae.certificate(item).status == EpistemicStatus.UNKNOWN for item in invalidated)
    assert kae.is_admissible("other-child")
    assert len(kae.history["root"]) == 2


def test_tms_retracts_and_atms_marks_assumption_environment_nogood():
    tms = TruthMaintenanceSystem()
    tms.assert_assumption("a")
    tms.derive("b", ["a"])
    assert tms.accepted("b")
    tms.retract("a")
    assert not tms.accepted("b")

    atms = AssumptionBasedTMS()
    atms.assume("a")
    atms.derive("b", ["a"])
    assert atms.conditionally_supported("b")
    assert not atms.unconditionally_supported("b")
    atms.mark_nogood({"a"})
    assert not atms.conditionally_supported("b")


def test_contamination_benchmark_contracts():
    from scripts.kae_contamination_recovery_benchmark import run_case

    row = run_case(1, 3)
    assert row["before_invalidation"]["kae_admitted"] is False
    assert row["before_invalidation"]["tms_unconditional"] is True
    assert row["before_invalidation"]["atms_conditional"] is True
    assert row["before_invalidation"]["atms_unconditional"] is False
    assert row["after_invalidation"]["kae_independent_retained"] is True
    assert row["after_invalidation"]["tms_independent_retained"] is True
    assert row["recovery"]["kae"] is True
    assert row["recovery"]["tms"] is True
    assert row["recovery"]["atms_conditional"] is True
    assert row["kae_history_preserved"] is True

def test_missing_or_failing_source_verifier_fails_closed():
    no_verifier = KnowledgeAccountabilityEngine()
    rejected = no_verifier.admit_source(
        "x", "purported observation", source_id="sensor:any",
        source_type="direct_observation", scope={"test"},
    )
    assert rejected.status == EpistemicStatus.HYPOTHESIZED
    failing_verifier = KnowledgeAccountabilityEngine(
        source_verifier=lambda *_: (_ for _ in ()).throw(RuntimeError("verifier unavailable"))
    )
    rejected = failing_verifier.admit_source(
        "y", "purported observation", source_id="sensor:any",
        source_type="direct_observation", scope={"test"},
    )
    assert rejected.status == EpistemicStatus.HYPOTHESIZED
