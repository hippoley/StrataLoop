import unittest
from copy import deepcopy
from strataloop.sat_probe import report, verify_report, generate, run, check


class SatProbeTests(unittest.TestCase):
    def test_replay_and_positive_control(self):
        r = report()
        self.assertTrue(verify_report(r))
        self.assertEqual(len(r["tasks"]), 96)
        self.assertEqual(r["totals"]["cache_hits"], 88)
        self.assertLess(r["totals"]["reuse"], r["totals"]["fresh"])
        for task, row in zip(r["tasks"], r["reuse"]):
            self.assertTrue(check(task, row["witness"])[0])
        self.assertFalse(r["rsi_verified"])

    def test_tampered_total_and_witness_fail(self):
        r = report()
        for field in ("total", "witness"):
            bad = deepcopy(r)
            if field == "total":
                bad["totals"]["reuse"] -= 1
            else:
                bad["reuse"][0]["witness"][0] ^= 1
            self.assertFalse(verify_report(bad))

    def test_cache_miss_after_constraint_change(self):
        tasks = [{"id": "a", "family": 0, "n": 1, "clauses": [[-1]]},
                 {"id": "b", "family": 0, "n": 1, "clauses": [[1]]}]
        rows = run(tasks, True)
        self.assertFalse(rows[1]["cache_hit"])
        self.assertEqual(rows[1]["witness"], [1])
        self.assertGreater(rows[1]["search_inspections"], 1)

    def test_no_reuse_opportunity(self):
        r = report(families=4, turns=1)
        self.assertEqual(r["totals"]["fresh"], r["totals"]["reuse"])
        self.assertEqual(r["totals"]["cache_hits"], 0)
