import unittest
from strataloop.witness_transfer import Graph
from strataloop.structural_comparison import propose, ComparisonStore
from strataloop.component_composition import compose
from strataloop.related_graph import dsatur


class StructuralComparisonTests(unittest.TestCase):
    def test_valid_proposal(self):
        a=Graph(3,((0,1),(1,2)))
        b=Graph(3,((0,2),(1,2)))
        self.assertTrue(b.accepts(propose(a,b,(0,1,0))))

    def test_invalid_source(self):
        a=Graph(2,((0,1),))
        self.assertIsNone(propose(a,a,(0,0)))

    def test_collision_cannot_admit_invalid_certificate(self):
        a=Graph(6,((0,1),(1,2),(2,3),(3,4),(4,5),(0,5)))
        b=Graph(6,((0,1),(0,2),(1,2),(3,4),(3,5),(4,5)))
        self.assertIsNone(propose(a,b,(0,1,0,1,0,1)))

    def test_proposal_store_and_fallback(self):
        a=Graph(3,((0,1),(1,2)))
        b=Graph(3,((0,2),(1,2)))
        store=ComparisonStore("proposal")
        compose(a,store,dsatur)
        self.assertEqual(compose(b,store,dsatur)["calls"],0)
        self.assertEqual(compose(Graph(3,((0,1),(1,2),(0,2))),store,dsatur)["calls"],1)

    def test_vf2pp_when_installed(self):
        try:
            import networkx as nx
        except ImportError:
            self.skipTest("optional NetworkX")
        if not hasattr(nx,"vf2pp_isomorphism"):
            self.skipTest("VF2++ unavailable")
        a=Graph(4,((0,1),(1,2),(2,3)))
        b=Graph(4,((0,2),(0,3),(1,3)))
        store=ComparisonStore("vf2pp")
        compose(a,store,dsatur)
        result=compose(b,store,dsatur)
        self.assertEqual(result["calls"],0)
        self.assertTrue(b.accepts(result["coloring"]))
