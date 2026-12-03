import unittest
from strataloop.witness_transfer import Graph
from strataloop.component_composition import ComponentStore, components, compose, run
from strataloop.related_graph import dsatur


class ComponentCompositionTests(unittest.TestCase):
    def test_partition_and_isolated_vertex(self):
        graph = Graph(5, ((0,2),(1,3)))
        self.assertEqual([v for v,g in components(graph)], [[0,2],[1,3],[4]])

    def test_relocated_components_reused(self):
        store = ComponentStore()
        a = Graph(5, ((0,1),(1,2),(3,4)))
        b = Graph(5, ((0,1),(2,3),(3,4)))
        first = compose(a,store,dsatur)
        second = compose(b,store,dsatur)
        self.assertEqual(first["calls"],2)
        self.assertEqual(second["calls"],0)
        self.assertEqual(second["hits"],2)
        self.assertTrue(b.accepts(second["coloring"]))

    def test_new_bridge_requires_new_solution(self):
        store = ComponentStore()
        compose(Graph(4,((0,1),(2,3))),store,dsatur)
        graph = Graph(4,((0,1),(1,2),(2,3)))
        result = compose(graph,store,dsatur)
        self.assertEqual(result["calls"],1)
        self.assertEqual(result["hits"],0)
        self.assertTrue(graph.accepts(result["coloring"]))

    def test_reject_invalid_certificate(self):
        graph = Graph(2,((0,1),))
        with self.assertRaises(ValueError):
            ComponentStore().put(graph,[0,0])

    def test_unresolved_not_cached(self):
        graph = Graph(2,((0,1),))
        store = ComponentStore()
        self.assertIsNone(compose(graph,store,lambda t:None)["coloring"])
        self.assertEqual(len(store.entries),0)

    def test_capacity_and_no_cache_control(self):
        store = ComponentStore(1)
        a = Graph(2,((0,1),))
        b = Graph(1,())
        store.put(a,[0,1])
        store.put(b,[0])
        self.assertIsNone(store.get(a))
        self.assertEqual(store.get(b),(0,))
        graph = Graph(4,((0,1),(2,3)))
        r = compose(graph,ComponentStore(0),dsatur)
        self.assertEqual(r["calls"],2)

    def test_stream_retains_components_across_tasks(self):
        tasks = [{"id":"a","n":5,"edges":[[0,1],[1,2],[3,4]]},
                 {"id":"b","n":5,"edges":[[0,1],[2,3],[3,4]]}]
        r = run(tasks,"cached",dsatur)
        self.assertEqual(r["completed"],2)
        self.assertEqual(r["calls"],2)
        self.assertEqual(r["hits"],2)
