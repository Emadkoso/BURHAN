"""Deterministic unit tests for V8 research prototype."""
import unittest
from burhan_research_v8 import search, evaluate, gate, candidates

class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.train=[{"x":i/10,"y":(i/10)**2} for i in range(-20,21)]
        self.val=[{"x":i/13,"y":(i/13)**2} for i in range(-18,19)]
        self.test=[{"x":i/17,"y":(i/17)**2} for i in range(-16,17)]
    def test_quadratic(self):
        r=search(self.train,self.val,"y",["x"],budget=20)
        self.assertLess(evaluate(r,self.test,"y")["test_mse"],1e-12)
        self.assertEqual(gate(r,self.val,"y",0.01)["decision"],"CANDIDATE")
        self.assertLessEqual(r.evaluations,20)
    def test_abstain_constant(self):
        rows=[{"x":i,"y":1} for i in range(20)]
        r=search(rows,rows,"y",["x"])
        self.assertEqual(gate(r,rows,"y",0.01)["decision"],"ABSTAIN")
    def test_invalid(self):
        with self.assertRaises(ValueError):
            search(self.train,self.val,"y",["y"])
        with self.assertRaises(ValueError):
            evaluate(search(self.train,self.val,"y",["x"]),[],"y")
    def test_determinism(self):
        a=search(self.train,self.val,"y",["x"])
        b=search(self.train,self.val,"y",["x"])
        self.assertEqual(a,b)

if __name__=="__main__":
    unittest.main()
