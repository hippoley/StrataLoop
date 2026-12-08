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


    def test_failure_feedback_never_rewards_cheap_failed_probe_before_aging(self):
        k=MultiRoundKernel(adaptive=True)
        scope=(2,2)
        for action,cost in (("constant_one",1),("constant_zero",1000),("memory",10000),("g3",10**12)):
            for _ in range(32):
                before=k._score(scope,action)
                k._observe(scope,action,False,cost)
                self.assertLess(k._score(scope,action),before)

    def test_success_reward_is_cost_sensitive(self):
        from fractions import Fraction
        k=MultiRoundKernel(adaptive=True)
        scope=(2,2)
        prior=k._score(scope,"g3")
        self.assertEqual(prior,Fraction(1,20000))
        k._observe(scope,"g3",True,1000)
        k._observe(scope,"m22",True,100000)
        self.assertGreater(k._score(scope,"g3"),prior)
        self.assertLess(k._score(scope,"m22"),prior)
        self.assertEqual(k._score(scope,"g3"),Fraction(2,21000))

    def test_statistics_aging_is_bounded_and_scope_isolated(self):
        k=MultiRoundKernel(adaptive=True)
        scope=(2,2)
        other=(3,2)
        for i in range(200):
            k._observe(scope,"g3",i%2==0,1000)
        a,h,total=k.statistics[(scope,"g3")]
        self.assertTrue(1<=a<=64)
        self.assertTrue(0<=h<=a)
        self.assertGreater(total,0)
        self.assertEqual(k._score(other,"g3"),k._score(other,"m22"))
        self.assertEqual(k.policy_updates,200)
