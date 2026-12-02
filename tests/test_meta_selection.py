import unittest
from strataloop.meta_selection import cohort, run_arm, SOLVERS


class MetaSelectionTests(unittest.TestCase):
    def test_cohort_disjoint(self):
        a,b=cohort(1,40),cohort(2,40)
        self.assertFalse({t["id"] for t in a}&{t["id"] for t in b})
        self.assertEqual(a,cohort(1,40))

    def test_equal_search_budget_and_state_change(self):
        def evaluate(name,tasks):
            return {"solver":name,"elapsed_ns":SOLVERS.index(name)+1,
                    "completed":len(tasks),"rows":[],"conflicts":0}
        schedule=[([1],[2]) for _ in range(4)]
        fixed=run_arm(False,schedule,[3],evaluate)
        adaptive=run_arm(True,schedule,[3],evaluate)
        for arm in (fixed,adaptive):
            self.assertEqual(sum(len(g["search"]) for g in arm["generations"]),8)
        self.assertNotEqual(adaptive["generations"][0]["next_order"],list(SOLVERS))
        self.assertEqual(fixed["final_order"],list(SOLVERS))
