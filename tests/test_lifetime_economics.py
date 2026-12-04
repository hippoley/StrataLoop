import unittest
from strataloop.lifetime_economics import summarize, deploy


class LifetimeEconomicsTests(unittest.TestCase):
    def test_training_paid_once_and_break_even(self):
        rows=[{"incremental":100,"witness":120,"learned":60}]*3
        r=summarize(rows,90)
        self.assertEqual([h["net_saving_ns"] for h in r["history"]],[-50,-10,30])
        self.assertEqual(r["first_break_even"],3)
        self.assertTrue(r["positive_final"])
        self.assertFalse(r["rsi_verified"])

    def test_best_fixed_not_per_generation_oracle(self):
        r=summarize([{"incremental":10,"witness":90,"learned":40},
                     {"incremental":90,"witness":10,"learned":40}],0)
        self.assertEqual(r["history"][-1]["best_fixed_ns"],100)
        self.assertEqual(r["history"][-1]["net_saving_ns"],20)

    def test_no_break_even(self):
        r=summarize([{"incremental":10,"witness":20,"learned":10}]*6,1)
        self.assertIsNone(r["first_break_even"])
        self.assertFalse(r["positive_final"])

    def test_invalid_costs(self):
        for v in (0,-1,True,1.5):
            with self.assertRaises(ValueError):
                summarize([{"incremental":10,"witness":20,"learned":v}],0)

    def test_deploy_uses_only_selected_solver(self):
        tasks=[{"id":"a","n":2,"edges":[[0,1]]}]
        calls=[]
        def solver(tasks,mode):
            calls.append(mode)
            return {"rows":[{"id":"a","coloring":[0,1]}]}
        ticks=iter([100,110])
        r=deploy(tasks,"learned",{"constant":True},solver,lambda:next(ticks))
        self.assertEqual(calls,["witness"])
        self.assertEqual(r["elapsed_ns"],10)

    def test_invalid_certificate_fails_closed(self):
        tasks=[{"id":"a","n":2,"edges":[[0,1]]}]
        with self.assertRaises(ValueError):
            deploy(tasks,"incremental",None,lambda t,m:{"rows":[{"id":"a","coloring":[0,0]}]})
