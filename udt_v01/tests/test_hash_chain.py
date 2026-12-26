import unittest

from udt_v01.hash_chain import TraceLog, verify_hash_chain
from udt_v01.spec import GENESIS_HASH


class TestHashChain(unittest.TestCase):
    def test_valid_chain_links_from_genesis(self) -> None:
        log = TraceLog()
        e0 = log.append(event_id="E0", stage="OBSERVATION", payload={"source": "log-1", "cpu": 42})
        e1 = log.append(
            event_id="E1",
            stage="INFERENCE",
            payload={"claim": "CPU is 42%"},
            expected_upstream_event_ids=("E0",),
        )
        e2 = log.append(
            event_id="E2",
            stage="DECISION",
            payload={"action": "report"},
            expected_upstream_event_ids=("E1",),
            verdict="PERMITTED",
        )
        self.assertEqual(e0.prev_event_hash, GENESIS_HASH)
        self.assertEqual(e1.prev_event_hash, e0.event_hash)
        self.assertEqual(e2.prev_event_hash, e1.event_hash)

        cp = log.checkpoint("CP-1", signing_secret="test-secret")
        rep = log.verify(checkpoint=cp, signing_secret="test-secret")
        self.assertEqual(rep.status, "VALID")
        self.assertEqual(rep.event_count, 3)
        self.assertEqual(rep.chain_head_hash, e2.event_hash)
        self.assertTrue(rep.checkpoint_checked)
        self.assertEqual(rep.checkpoint_id, "CP-1")

    def test_duplicate_event_id_rejected(self) -> None:
        log = TraceLog()
        log.append(event_id="E0", stage="OBSERVATION", payload={"x": 1})
        with self.assertRaises(ValueError):
            log.append(event_id="E0", stage="OBSERVATION", payload={"x": 2})

    def test_empty_log_valid_against_empty_checkpoint(self) -> None:
        log = TraceLog()
        cp = log.checkpoint("CP-EMPTY")
        rep = verify_hash_chain(log.events, checkpoint=cp)
        self.assertEqual(rep.status, "VALID")
        self.assertEqual(rep.chain_head_hash, GENESIS_HASH)


if __name__ == "__main__":
    unittest.main()
