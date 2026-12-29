import unittest
from .paragraph_discovery import discover_paragraphs


class ParagraphDiscoveryTests(unittest.TestCase):
    def test_conflict_and_offsets(self):
        text = "علي يحب عمر. علي لا يحب عمر. علي يحب عمر؟"
        rows = discover_paragraphs(text, "doc")
        self.assertEqual(rows[-1]["status"], "INCONSISTENT")
        self.assertEqual(len(rows[-1]["evidence"]), 2)
        for row in rows:
            self.assertEqual(text[row["start"]:row["end"]], row["text"])
        for evidence in rows[-1]["evidence"]:
            _, a, b = evidence.split(":")
            self.assertIn("يحب", text[int(a):int(b)])

    def test_questions_not_evidence(self):
        rows = discover_paragraphs("علي يحب عمر؟ علي يحب عمر؟", "doc")
        self.assertEqual([r["status"] for r in rows], ["UNKNOWN", "UNKNOWN"])

    def test_reported_speech_not_split(self):
        rows = discover_paragraphs("قال خالد: علي يحب عمر. علي يحب عمر؟", "doc")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "UNSUPPORTED")

    def test_paragraph_scope(self):
        rows = discover_paragraphs("علي يحب عمر.\n\nعمر يحب علي؟", "doc")
        self.assertEqual(rows[-1]["status"], "UNKNOWN")
        self.assertEqual(discover_paragraphs("علي يحب عمر؟", "other")[0]["status"], "UNKNOWN")

    def test_multiline_sentence(self):
        rows = discover_paragraphs("علي يحب\nعمر. علي يحب عمر؟", "doc")
        self.assertEqual(rows[-1]["status"], "SUPPORTED")

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            discover_paragraphs("x", "")
        with self.assertRaises(ValueError):
            discover_paragraphs(None, "doc")
