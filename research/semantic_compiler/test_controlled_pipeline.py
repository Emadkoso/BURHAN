import unittest
from .controlled_pipeline import analyze

class ControlledPipelineTests(unittest.TestCase):
    def test_agreement(self):
        r = analyze("يقرأ أحمد كتاب")
        self.assertEqual(r.status, "CANDIDATES")
        self.assertEqual(r.readings[0].subject.lemma, "أحمد")
        self.assertEqual(r.readings[0].obj.lemma, "كتاب")

    def test_feminine(self):
        self.assertEqual(analyze("تقرأ سارة رسالة").status, "CANDIDATES")
        self.assertEqual(analyze("يقرأ سارة رسالة").status, "NO_MATCH")

    def test_unknown(self):
        r = analyze("يقرأ أحمد قصة")
        self.assertEqual(r.status, "UNSUPPORTED")
        self.assertFalse(r.readings)
        self.assertFalse(r.tokens[-1].analyses)

    def test_offsets(self):
        s = "  يقرأ  أحمد كتاب"
        for t in analyze(s).tokens:
            self.assertEqual(s[t.start:t.end], t.surface)

    def test_no_implicit_or_punctuation(self):
        for s in ("يقرأ كتاب", "يقرأ أحمد كتاب؟", "", "يقرأ أحمد كتاب ثم"):
            self.assertEqual(analyze(s).status, "UNSUPPORTED")

    def test_second_person_not_third(self):
        r = analyze("تقرأ أحمد كتاب")
        self.assertEqual(r.status, "NO_MATCH")

    def test_invalid_type(self):
        with self.assertRaises(TypeError):
            analyze(None)
