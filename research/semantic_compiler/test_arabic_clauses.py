import unittest
from .arabic_clauses import analyze

class ClauseTests(unittest.TestCase):
    def test_roles(self):
        c = analyze("يقرأ أحمد الكتاب")[0]
        self.assertEqual((c.verb, c.subject, c.object), ("قرأ", "أحمد", "الكتاب"))

    def test_gender(self):
        self.assertIsNotNone(analyze("تكتب سارة الرسالة"))
        self.assertIsNone(analyze("يكتب سارة الرسالة"))

    def test_reference_requires_context(self):
        s = "تقرأ سارة الكتاب. تكتب هي الرسالة"
        self.assertIsNone(analyze(s))
        c = analyze(s, same_subject=True)[1]
        self.assertEqual((c.subject, c.subject_source), ("سارة", "prior_subject"))

    def test_ambiguous_reference(self):
        self.assertIsNone(analyze("يقرأ أحمد خالد. يكتب هو الكتاب", same_subject=True))

    def test_unknown_and_unparsed(self):
        for s in ("يقرأ هو الكتاب", "قرأ أحمد الكتاب", "يقرأ أحمد الكتاب. كلام مجهول",
                  "هل يقرأ أحمد الكتاب", "يقرأ أحمد الكتاب؟"):
            with self.subTest(s=s):
                self.assertIsNone(analyze(s, same_subject=True))

if __name__ == "__main__":
    unittest.main()
