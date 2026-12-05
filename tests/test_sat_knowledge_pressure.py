import unittest
from strataloop.sat_knowledge_pressure import experiment,fixture
from strataloop.sat_encoding_match import structural_fingerprint,discover_mapping

class PressureTests(unittest.TestCase):
    def test_collision_not_equivalence(self):
        a,b=fixture()
        self.assertEqual(structural_fingerprint(a["n"],a["clauses"]),structural_fingerprint(b["n"],b["clauses"]))
        self.assertEqual(discover_mapping(a["n"],a["clauses"],b["clauses"])["status"],"NOT_PROVEN")
    def test_bounded_pressure(self):
        r=experiment()
        self.assertEqual(len(r["rows"]),8)
        for row in r["rows"]:
            self.assertEqual(row["checked"],8 if row["collision"] else 0)
            self.assertEqual(row["truncated"],row["collision"])
            self.assertEqual(row["route"],"native")
        self.assertFalse(r["rsi_verified"])
