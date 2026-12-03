import unittest
from strataloop.witness_transfer import Graph
from strataloop.structural_match import match, reuse
from strataloop.structural_reuse import StructuralStore
from strataloop.component_composition import compose
from strataloop.related_graph import dsatur


class StructuralReuseTests(unittest.TestCase):
    def setUp(self):
        self.a=Graph(4,((0,1),(1,2),(2,3)))
        self.b=Graph(4,((0,2),(0,3),(1,3)))
        self.colors=(0,1,0,1)

    def test_automatic_mapping(self):
        mapping,steps=match(self.a,self.b)
        self.assertIsNotNone(mapping)
        self.assertEqual({tuple(sorted((mapping[u],mapping[v]))) for u,v in self.a.edges},set(self.b.edges))
        self.assertGreater(steps,0)
        colors,_=reuse(self.a,self.b,self.colors)
        self.assertTrue(self.b.accepts(colors))

    def test_budget_exhaustion(self):
        for budget in (0,1):
            mapping,steps=match(self.a,self.b,budget)
            self.assertIsNone(mapping)
            self.assertLessEqual(steps,budget)

    def test_signature_collision_not_equivalence(self):
        cycle=Graph(6,((0,1),(1,2),(2,3),(3,4),(4,5),(0,5)))
        triangles=Graph(6,((0,1),(0,2),(1,2),(3,4),(3,5),(4,5)))
        from strataloop.structural_match import signature
        self.assertEqual(signature(cycle),signature(triangles))
        mapping,_=match(cycle,triangles,10000)
        self.assertIsNone(mapping)

    def test_invalid_source_witness(self):
        colors,_=reuse(self.a,self.b,(0,0,0,0))
        self.assertIsNone(colors)

    def test_store_reuses_relabeling(self):
        store=StructuralStore()
        self.assertEqual(compose(self.a,store,dsatur)["calls"],1)
        result=compose(self.b,store,dsatur)
        self.assertEqual(result["calls"],0)
        self.assertEqual(store.structural_hits,1)
        self.assertTrue(self.b.accepts(result["coloring"]))

    def test_eviction_updates_index(self):
        store=StructuralStore(1)
        store.put(self.a,self.colors)
        store.put(Graph(2,((0,1),)),(0,1))
        self.assertIsNone(store.get(self.b))
        self.assertEqual(sum(len(v) for v in store.index.values()),1)

    def test_disabled_matching_falls_back(self):
        store=StructuralStore(budget=0)
        store.put(self.a,self.colors)
        result=compose(self.b,store,dsatur)
        self.assertEqual(result["calls"],1)
        self.assertEqual(store.steps,0)
