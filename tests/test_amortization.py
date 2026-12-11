import unittest
from strataloop.amortization import run


class AmortizationTests(unittest.TestCase):
    def test_same_deployment_and_discovery_budget(self):
        calls=[]
        def fake(s,t):
            calls.append((s,tuple(t)))
            return {"solver":s,"elapsed_ns":1,"completed":len(t)}
        for mode,expected in (("direct",0),("fixed_policy",6),("one_shot",4)):
            calls.clear()
            r=run(mode,[0],[[1],[2],[3]],fake)
            self.assertEqual(r["completed"],3)
            self.assertEqual(sum(t==(0,) for _,t in calls),expected)
            self.assertEqual([t for _,t in calls if t!=(0,)],[(1,),(2,),(3,)])
