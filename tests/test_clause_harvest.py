import unittest
from strataloop.clause_harvest import candidates,replay,harvest

class ClauseHarvestTests(unittest.TestCase):
    def test_proof_filtering(self):
        lines=["d 1 0","c comment","1 0","1 1 0","1 -1 0","0","3 0","2","-2 0"]
        self.assertEqual(candidates(lines,2),[[1],[-2]])

    def test_limits(self):
        self.assertEqual(candidates(["1 2 0","1 0","2 0"],2,max_width=1,max_candidates=1),[[1]])
        self.assertEqual(candidates(["d 1 0","1 0"],2,max_lines=1),[])

    def test_target_revalidation(self):
        source=[[1],[-1,2],[-2,3]]
        target=[[-1,2],[-2,3]]
        self.assertEqual(replay(3,source,[[3]])["accepted"],[[3]])
        self.assertEqual(replay(3,target,[[3]])["accepted"],[])

    def test_global_budget(self):
        result=replay(3,[[1],[-1,2],[-2,3]],[[2],[3]],budget=1)
        self.assertEqual(result["inspections"],1)
        self.assertEqual(result["accepted"],[])
        self.assertEqual([r["status"] for r in result["rows"]],["UNRESOLVED","UNRESOLVED"])

    def test_solver_proof_interface(self):
        try:
            import pysat
        except ImportError:
            self.skipTest("optional SAT dependency")
        result=harvest(2,[[1,2],[1,-2],[-1,2],[-1,-2]])
        self.assertEqual(result["source_status"],"UNSAT_UNVERIFIED")
        self.assertFalse(result["rsi_verified"])
        self.assertIsInstance(result["proposals"],list)
