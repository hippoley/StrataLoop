import unittest
from strataloop.genome_probe import Genome, mutate, arm


class GenomeProbeTests(unittest.TestCase):
    def test_mutations_are_structural(self):
        g=Genome()
        a,b=mutate(g)
        self.assertNotEqual(a.ranking,g.ranking)
        self.assertNotEqual(b.exploration,g.exploration)
        self.assertEqual(a.exploration,g.exploration)
        self.assertEqual(b.ranking,g.ranking)

    def test_equal_meta_budget_and_fixed_policy(self):
        def fake(s,t):
            return {"solver":s,"elapsed_ns":1,"completed":len(t),"rows":[]}
        e=[([1],[2]),([3],[4])]
        stages=[(e,e)]*3
        fixed=arm("fixed",stages,e,fake)
        evolving=arm("evolving",stages,e,fake)
        self.assertEqual(fixed["final_genome"],{"ranking":"recent","exploration":"rotate"})
        for a in (fixed,evolving):
            self.assertEqual(sum(len(g["contenders"]) for g in a["ledger"]),9)
            self.assertEqual(a["audit"]["completed"],2)
