import unittest
from .morph_candidates import Analysis
from .syntax_lattice import vso_readings

class SyntaxTests(unittest.TestCase):
    def test_agreement(self):
        v = Analysis("قرأ","verb",(("tense","present"),("person","3"),("gender","f")))
        s = Analysis("سارة","proper",(("number","singular"),("gender","f")))
        wrong = Analysis("أحمد","proper",(("number","singular"),("gender","m")))
        obj = Analysis("كتاب","noun",(("number","singular"),))
        self.assertEqual(len(vso_readings([v],[s,wrong],[obj])), 1)
        self.assertEqual(vso_readings([v],[wrong],[obj]), ())

    def test_ambiguity_preserved(self):
        v = Analysis("قرأ","verb",(("tense","present"),("person","3"),("gender","m")))
        a = Analysis("أحمد","proper",(("number","singular"),("gender","m")))
        b = Analysis("خالد","proper",(("number","singular"),("gender","m")))
        self.assertEqual(len(vso_readings([v],[a,b],[a])), 2)
