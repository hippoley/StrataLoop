import unittest
from strataloop.sat_knowledge_lifetime import summarize,MODES

class LifetimeTests(unittest.TestCase):
    def test_complete_pair_keeps_acquisition_cost(self):
        rows=[{"arms":{m:{"wall_ns":100 if m!="persistent" else v,"status":"SAT_VERIFIED"} for m in MODES}} for v in (150,20,20)]
        r=summarize(rows)
        self.assertEqual(r["pairs"]["native"]["saving_ns"],110)
        self.assertFalse(r["rsi_verified"])
    def test_incomplete_pair_cannot_claim_savings(self):
        row={"arms":{m:{"wall_ns":100,"status":"SAT_VERIFIED"} for m in MODES}}
        row["arms"]["native"]["status"]="UNRESOLVED"
        r=summarize([row])
        self.assertIsNone(r["pairs"]["native"]["saving_ns"])
        self.assertTrue(r["pairs"]["portfolio"]["comparable"])
    def test_invalid_cost_rejected(self):
        row={"arms":{m:{"wall_ns":True,"status":"SAT_VERIFIED"} for m in MODES}}
        with self.assertRaises(ValueError):
            summarize([row])

    def test_refined_comparison_requires_full_coverage(self):
        row={"arms":{m:{"wall_ns":100,"status":"SAT_VERIFIED"} for m in MODES}}
        row["arms"]["refined"]["wall_ns"]=80
        self.assertEqual(summarize([row])["pairs"]["refined_vs_persistent"]["saving_ns"],20)
        row["arms"]["refined"]["status"]="UNRESOLVED"
        self.assertIsNone(summarize([row])["pairs"]["refined_vs_persistent"]["saving_ns"])
