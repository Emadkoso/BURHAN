import unittest

from udt_v01.gap_detector import detect_trace_gaps
from udt_v01.hash_chain import TraceLog


class TestTraceGaps(unittest.TestCase):
    def test_root_event_without_upstream_is_not_required_not_gap(self) -> None:
        log = TraceLog()
        log.append(event_id="OBS-1", stage="OBSERVATION", payload={"val": 10})
        gaps = detect_trace_gaps(log.events)
        self.assertEqual(gaps.status, "COMPLETE")
        self.assertFalse(gaps.has_gaps)
        self.assertEqual(gaps.events[0].status, "NOT_REQUIRED")
        self.assertEqual(gaps.events[0].missing_upstream_event_ids, ())

    def test_missing_upstream_reference_flagged_and_blocks_permitted(self) -> None:
        log = TraceLog()
        log.append(event_id="OBS-1", stage="OBSERVATION", payload={"val": 10})
        log.append(
            event_id="DEC-1",
            stage="DECISION",
            payload={"claim": "approved"},
            expected_upstream_event_ids=("OBS-1", "INF-MISSING"),
            verdict="PERMITTED",
        )
        gaps = detect_trace_gaps(log.events)
        self.assertEqual(gaps.status, "TRACE_GAP")
        self.assertTrue(gaps.has_gaps)
        self.assertEqual(gaps.gap_event_ids, ("DEC-1",))
        dec_gap = gaps.events[1]
        self.assertEqual(dec_gap.observed_upstream_event_ids, ("OBS-1",))
        self.assertEqual(dec_gap.missing_upstream_event_ids, ("INF-MISSING",))
        self.assertEqual(dec_gap.effective_verdict, "TRACE_GAP")

    def test_referencing_future_event_is_treated_as_gap(self) -> None:
        log = TraceLog()
        log.append(
            event_id="INF-1",
            stage="INFERENCE",
            payload={"claim": "uses future"},
            expected_upstream_event_ids=("OBS-LATER",),
            observed_upstream_event_ids=("OBS-LATER",),
            verdict="PERMITTED",
        )
        log.append(event_id="OBS-LATER", stage="OBSERVATION", payload={"val": 99})
        gaps = detect_trace_gaps(log.events)
        self.assertEqual(gaps.status, "TRACE_GAP")
        self.assertEqual(gaps.events[0].missing_upstream_event_ids, ("OBS-LATER",))
        self.assertEqual(gaps.events[0].effective_verdict, "TRACE_GAP")


if __name__ == "__main__":
    unittest.main()
