from dataclasses import replace
import unittest

from udt_v01.hash_chain import TraceLog, verify_hash_chain


def _build_three_event_log() -> TraceLog:
    log = TraceLog()
    log.append(event_id="E0", stage="OBSERVATION", payload={"msg": "CPU 42%"}, timestamp_utc="2026-12-26T10:00:00Z")
    log.append(
        event_id="E1",
        stage="INFERENCE",
        payload={"msg": "System normal"},
        expected_upstream_event_ids=("E0",),
        timestamp_utc="2026-12-26T10:00:01Z",
    )
    log.append(
        event_id="E2",
        stage="DECISION",
        payload={"msg": "Keep running"},
        expected_upstream_event_ids=("E1",),
        verdict="PERMITTED",
        timestamp_utc="2026-12-26T10:00:02Z",
    )
    return log


class TestTampering(unittest.TestCase):
    def test_single_character_mutation_detected(self) -> None:
        log = _build_three_event_log()
        events = list(log.events)
        events[1] = replace(events[1], payload={"msg": "System normaX"})
        rep = verify_hash_chain(events)
        self.assertEqual(rep.status, "TAMPER_DETECTED")
        self.assertTrue(any("PAYLOAD_HASH_MISMATCH" in r for r in rep.reasons))

    def test_internal_event_deletion_detected(self) -> None:
        log = _build_three_event_log()
        events = [log.events[0], log.events[2]]
        rep = verify_hash_chain(events)
        self.assertEqual(rep.status, "TAMPER_DETECTED")
        self.assertTrue(any("PREV_HASH_MISMATCH" in r or "SEQ_MISMATCH" in r for r in rep.reasons))

    def test_swapped_events_detected(self) -> None:
        log = _build_three_event_log()
        events = [log.events[1], log.events[0], log.events[2]]
        rep = verify_hash_chain(events)
        self.assertEqual(rep.status, "TAMPER_DETECTED")

    def test_tail_truncation_detected_via_checkpoint(self) -> None:
        log = _build_three_event_log()
        cp = log.checkpoint("CP-TAIL", signing_secret="s3cr3t")
        truncated = log.events[:-1]
        rep = verify_hash_chain(truncated, checkpoint=cp, signing_secret="s3cr3t")
        self.assertEqual(rep.status, "TRUNCATION_DETECTED")
        self.assertTrue(any("CHECKPOINT_TRUNCATION" in r for r in rep.reasons))

    def test_uncheckpointed_extra_tail_detected(self) -> None:
        log = _build_three_event_log()
        cp = log.checkpoint("CP-PREFIX")
        log.append(
            event_id="E3",
            stage="DECISION",
            payload={"msg": "sneaky extra"},
            expected_upstream_event_ids=("E2",),
            verdict="PERMITTED",
        )
        rep = verify_hash_chain(log.events, checkpoint=cp)
        self.assertEqual(rep.status, "TAMPER_DETECTED")
        self.assertTrue(any("UNCHECKPOINTED_TAIL" in r for r in rep.reasons))

    def test_invalid_checkpoint_signature_detected(self) -> None:
        log = _build_three_event_log()
        cp = log.checkpoint("CP-SIG", signing_secret="real-secret")
        rep = verify_hash_chain(log.events, checkpoint=cp, signing_secret="wrong-secret")
        self.assertEqual(rep.status, "TAMPER_DETECTED")
        self.assertIn("CHECKPOINT_SIGNATURE_INVALID", rep.reasons)


if __name__ == "__main__":
    unittest.main()
