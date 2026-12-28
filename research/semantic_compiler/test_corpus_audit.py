import tempfile
import unittest
from pathlib import Path
from .corpus_audit import audit

class AuditTests(unittest.TestCase):
    def test_counts_and_digest(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "fixture.tsv"
            p.write_text("(1:1:1:1)\tx\tN\tGEN\n(1:1:1:2)\ty\tP\tPREFIX\n"
                         "(1:2:1:1)\tz\tN\tNOM\n", encoding="utf-8")
            r = audit(p, "synthetic")
            self.assertEqual((r["segments"],r["words"],r["verses"],r["surahs"]), (3,2,2,1))
            self.assertEqual(r["tags"], {"N":2,"P":1})
            self.assertEqual(len(r["sha256"]), 64)

    def test_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.tsv"
            p.write_text("bad", encoding="utf-8")
            with self.assertRaises(ValueError):
                audit(p, "synthetic")
