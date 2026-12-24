import unittest

from burhan.cei.causal_model import CausalLink
from burhan.cei.world_model import WorldEntity, WorldRelation, WorldModelSnapshot


class WorldModelTests(unittest.TestCase):
    def setUp(self):
        self.a = WorldEntity("A", "PROCESS", "Input")
        self.b = WorldEntity("B", "OUTCOME", "Output")

    def test_snapshot_accepts_known_endpoints(self):
        relation = WorldRelation("R1", "A", "B", "ASSOCIATION", ("E1",))
        snapshot = WorldModelSnapshot("S1", (self.a, self.b), (relation,))
        self.assertEqual(snapshot.snapshot_id, "S1")

    def test_duplicate_entity_ids_rejected(self):
        with self.assertRaises(ValueError):
            WorldModelSnapshot("S1", (self.a, self.a))

    def test_dangling_relation_rejected(self):
        relation = WorldRelation("R1", "A", "MISSING", "ASSOCIATION")
        with self.assertRaises(ValueError):
            WorldModelSnapshot("S1", (self.a,), (relation,))

    def test_association_cannot_be_mislabeled_as_causation(self):
        with self.assertRaises(ValueError):
            WorldRelation("R1", "A", "B", "CAUSAL")

    def test_duplicate_attribute_keys_rejected(self):
        with self.assertRaises(ValueError):
            WorldEntity("A", "PROCESS", "Input", (("state", "x"), ("state", "y")))

    def test_causal_link_requires_existing_endpoints(self):
        link = CausalLink("C1", "A", "MISSING", "A may cause missing entity")
        with self.assertRaises(ValueError):
            WorldModelSnapshot("S1", (self.a, self.b), causal_links=(link,))

    def test_snapshot_accepts_typed_proposed_causal_link(self):
        link = CausalLink("C1", "A", "B", "A may affect B")
        snapshot = WorldModelSnapshot(
            "S1", (self.a, self.b), causal_links=(link,)
        )
        self.assertEqual(snapshot.causal_links[0].status, "PROPOSED")

    def test_snapshot_rejects_untyped_causal_link(self):
        with self.assertRaises(TypeError):
            WorldModelSnapshot("S1", (self.a, self.b), causal_links=("C1",))


if __name__ == "__main__":
    unittest.main()
