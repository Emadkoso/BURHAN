import unittest
from .quran_patterns import Candidate, candidates, resolve

class ReferenceTests(unittest.TestCase):
    def test_ambiguous(self):
        ms = [Candidate("a","m","singular",3,"s1"),
              Candidate("b","m","singular",3,"s2")]
        self.assertEqual(len(candidates("m","singular",3,ms)), 2)
        self.assertIsNone(resolve("m","singular",3,ms))
        self.assertEqual(resolve("m","singular",3,ms,explicit_links=["b"]), "b")
        self.assertIsNone(resolve("m","singular",3,ms,explicit_links=["a","b"]))

    def test_no_agreement(self):
        ms = [Candidate("a","f","singular",3,"s1")]
        self.assertIsNone(resolve("m","singular",3,ms,explicit_links=["a"]))

    def test_unique_is_not_proof(self):
        ms = [Candidate("a","m","singular",3,"s1")]
        self.assertIsNone(resolve("m","singular",3,ms))
