import hashlib
import unittest
from strataloop.multiround_kernel import MultiRoundKernel

def cnf(text):
    raw=text.encode()
    return raw,hashlib.sha256(raw).hexdigest()

class MultiRoundTests(unittest.TestCase):
    def test_feedback_inherited_across_tasks(self):
        calls=[]
        def native(task,conflicts,solver_name):
            calls.append(solver_name)
            return {"status":"SAT_VERIFIED","witness":[1,0]}
        k=MultiRoundKernel(native)
        a=cnf("p cnf 2 2\n1 0\n-2 0\n")
        b=cnf("p cnf 2 2\n-2 0\n1 0\n")
        first=k.run(*a,budget=4)
        second=k.run(*b,budget=4)
        self.assertEqual(first["generation"],1)
        self.assertEqual(second["events"][-1]["action"],"memory")
        self.assertEqual(second["status"],"SAT_VERIFIED")
        self.assertEqual(calls,["g3"])
        self.assertFalse(second["rsi_verified"])

    def test_budget_and_unverified_unsat(self):
        calls=[]
        def native(task,conflicts,solver_name):
            calls.append(solver_name)
            return {"status":"UNSAT_UNVERIFIED","witness":None}
        k=MultiRoundKernel(native)
        a=cnf("p cnf 1 2\n1 0\n-1 0\n")
        self.assertEqual(k.run(*a,budget=0)["events"],[])
        r=k.run(*a,budget=3)
        self.assertEqual(r["remaining"],0)
        self.assertEqual(r["status"],"UNRESOLVED")
        self.assertEqual(r["generation"],0)
        self.assertEqual(calls,["g3"])

    def test_reject_invalid_solver_certificate(self):
        k=MultiRoundKernel(lambda **kwargs: None)
        def native(task,conflicts,solver_name):
            return {"status":"SAT_VERIFIED","witness":[0]}
        k.solver=native
        with self.assertRaises(ValueError):
            k.run(*cnf("p cnf 1 1\n1 0\n"),budget=1)

    def test_multiple_solver_rounds(self):
        def native(task,conflicts,solver_name):
            return {"status":"SAT_VERIFIED","witness":[1,0]} if solver_name=="m22" else {"status":"UNRESOLVED","witness":None}
        k=MultiRoundKernel(native)
        r=k.run(*cnf("p cnf 2 2\n1 0\n-2 0\n"),budget=4)
        self.assertEqual([e["action"] for e in r["events"]],["constant_one","constant_zero","g3","m22"])
        self.assertEqual(r["remaining"],0)


    def test_adaptive_feedback_changes_solver_order(self):
        from unittest.mock import patch
        def native(task,conflicts,solver_name):
            return {"status":"SAT_VERIFIED","witness":[1,0]} if solver_name=="m22" else {"status":"UNRESOLVED","witness":None}
        k=MultiRoundKernel(native,adaptive=True)
        a=cnf("p cnf 2 2\n1 0\n-2 0\n")
        with patch("strataloop.multiround_kernel.perf_counter_ns",side_effect=range(0,1000000,1000)):
            first=k.run(*a,budget=4)
            second=k.run(*a,budget=1)
        self.assertEqual(first["status"],"SAT_VERIFIED")
        self.assertEqual(second["events"][0]["action"],"m22")
        self.assertEqual(second["status"],"SAT_VERIFIED")
        self.assertGreater(second["policy_updates"],first["policy_updates"])
        self.assertEqual(second["knowledge_generation"],1)

    def test_adaptive_memory_probe_moves_before_failed_constants(self):
        from unittest.mock import patch
        def native(task,conflicts,solver_name):
            return {"status":"SAT_VERIFIED","witness":[1,0]}
        k=MultiRoundKernel(native,adaptive=True)
        a=cnf("p cnf 2 2\n1 0\n-2 0\n")
        with patch("strataloop.multiround_kernel.perf_counter_ns",side_effect=range(0,1000000,1000)):
            k.run(*a,budget=4)
            r=k.run(*a,budget=2)
        self.assertEqual(r["events"][0]["action"],"memory")
        self.assertEqual(r["status"],"SAT_VERIFIED")
        self.assertEqual(r["remaining"],1)

    def test_fixed_baseline_does_not_update_statistics(self):
        k=MultiRoundKernel()
        r=k.run(*cnf("p cnf 1 1\n1 0\n"),budget=2)
        self.assertEqual(r["policy_updates"],0)
        self.assertEqual(k.statistics,{})
