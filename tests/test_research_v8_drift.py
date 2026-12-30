import unittest
from burhan_research_v8 import search
from burhan_research_v8.drift import DriftMonitor, Ledger, refit_after_alert

class DriftTests(unittest.TestCase):
    def test_alert_and_refit(self):
        rows=[{"x":i,"y":2*i} for i in range(20)]
        old=search(rows,rows,"y",["x"])
        monitor=DriftMonitor(0.01,window=4)
        ledger=Ledger()
        self.assertFalse(monitor.observe(0,0))
        for _ in range(4):
            alert=monitor.observe(0,2)
        self.assertTrue(alert)
        new=refit_after_alert(monitor,ledger,old,rows,rows,"y",["x"])
        self.assertEqual(ledger.records[0]["decision"],"RETIRED")
        self.assertEqual(ledger.records[1]["decision"],"CANDIDATE")
        self.assertAlmostEqual(new.model.predict({"x":3}),6)
    def test_no_alert(self):
        m=DriftMonitor(1,window=3)
        for _ in range(10):
            self.assertFalse(m.observe(1,1))
    def test_invalid(self):
        with self.assertRaises(ValueError): DriftMonitor(-1)
        with self.assertRaises(ValueError): DriftMonitor(1).observe(float("nan"),0)
        with self.assertRaises(ValueError): refit_after_alert(DriftMonitor(1),Ledger(),None,[],[],"y",["x"])

if __name__=="__main__": unittest.main()
