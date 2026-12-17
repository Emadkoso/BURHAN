from sentience.beliefs import EvidenceTracker


def _record(tracker, source, outcomes, domain="goal"):
    for supported in outcomes:
        if supported:
            tracker.support_source(source, domain)
        else:
            tracker.contradict_source(source, domain)


def test_beta_updates_reward_support_and_penalize_contradictions_cumulatively():
    tracker = EvidenceTracker()
    source = "opaque-70"
    _record(tracker, source, [True, False, True, False, True, False, True, True, True, True])
    assert 0.55 <= tracker.get_trust(source, "goal") <= 0.62
    assert tracker.sources[source].n_obs == 10


def test_deceptive_source_remains_below_unknown_default():
    tracker = EvidenceTracker()
    source = "opaque-20"
    _record(tracker, source, [False, False, True, False, False, True, False, False, False, False])
    assert tracker.get_trust(source, "goal") < tracker.DEFAULT_TRUST


def test_unknown_source_and_unseen_domain_keep_compatibility_default():
    tracker = EvidenceTracker()
    assert tracker.get_trust("brand-new") == 0.35
    _record(tracker, "known-source", [True] * 10, domain="hazard")
    assert tracker.get_trust("known-source", "goal") == 0.35


def test_domain_specific_trust_separates_hazard_and_goal_reliability():
    tracker = EvidenceTracker()
    source = "domain-specialist"
    _record(tracker, source, [True] * 10, domain="hazard")
    _record(tracker, source, [False] * 10, domain="goal")
    assert tracker.get_trust(source, "hazard") > 0.55
    assert tracker.get_trust(source, "goal") < 0.25


def test_drift_trace_triggers_strong_distrust_after_five_consecutive_wrongs():
    tracker = EvidenceTracker()
    source = "drifting-source"
    _record(tracker, source, [True] * 10)
    _record(tracker, source, [False] * 5)
    state = tracker.sources[source]
    consecutive_wrong, _, drift_events = state.domain_drift["goal"]
    assert drift_events == 1
    assert consecutive_wrong == 0
    assert tracker.get_trust(source, "goal") < 0.15
    assert state.domain_evidence["goal"][2] == 15


def test_drift_reset_recovers_after_four_verified_correct_claims():
    tracker = EvidenceTracker()
    source = "recovering-source"
    _record(tracker, source, [True] * 10)
    _record(tracker, source, [False] * 5)
    assert tracker.get_trust(source, "goal") < 0.15
    _record(tracker, source, [True] * 4)
    assert tracker.get_trust(source, "goal") > 0.45


def test_seven_correct_then_three_wrong_does_not_trigger_drift():
    tracker = EvidenceTracker()
    source = "unlucky-honest-source"
    _record(tracker, source, [True] * 7 + [False] * 3)
    consecutive_wrong, _, drift_events = tracker.sources[source].domain_drift["goal"]
    assert drift_events == 0
    assert consecutive_wrong == 3
    assert tracker.get_trust(source, "goal") < 0.45
