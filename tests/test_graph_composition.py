import unittest
from importlib.util import find_spec
from strataloop.graph_composition import solve_stream
from strataloop.related_graph import valid

@unittest.skipUnless(find_spec("pysat"),"native SAT extra required")
class CompositionTests(unittest.TestCase):
    def test_lazy_sync_after_hit_and_edge_replacement(self):
        a={"id":"a","n":4,"edges":[[0,1],[0,2],[1,2],[0,3],[1,3]]}
        b={"id":"b","n":4,"edges":[[0,1],[0,2],[1,2]]}
        c={"id":"c","n":4,"edges":[[0,1],[0,2],[1,2],[0,3],[2,3]]}
        tasks=[a,b,c,a]
        for mode in ("incremental","witness","hybrid"):
            r=solve_stream(tasks,mode)
            self.assertEqual(r["completed"],4)
            self.assertTrue(all(valid(t,x["coloring"]) for t,x in zip(tasks,r["rows"])))
            if mode=="witness":
                self.assertTrue(r["rows"][1]["hit"])
                self.assertFalse(r["rows"][1]["solved"])
                self.assertTrue(r["rows"][2]["solved"])
                self.assertEqual(r["rows"][2]["selectors"],6)

    def test_no_future_constraints_on_first_turn(self):
        tasks=[{"id":"a","n":3,"edges":[[0,1]]},
               {"id":"b","n":3,"edges":[[0,1],[0,2],[1,2]]}]
        r=solve_stream(tasks,"incremental")
        self.assertEqual([x["selectors"] for x in r["rows"]],[1,3])


    def test_mapped_witness_in_persistent_loop(self):
        source = {"id": "source", "n": 4,
                  "edges": [[0, 1], [0, 2], [1, 2], [1, 3]]}
        mapping = [2, 0, 3, 1]
        target = {"id": "target", "n": 4,
                  "edges": [[0, 1], [0, 2], [0, 3], [2, 3]],
                  "mapping_from_previous": mapping}
        for mode in ("witness", "hybrid"):
            result = solve_stream([source, target], mode)
            first, second = result["rows"]
            self.assertTrue(first["solved"])
            self.assertTrue(second["hit"])
            self.assertFalse(second["solved"])
            self.assertTrue(valid(target, second["coloring"]))
            self.assertEqual([second["coloring"][v] for v in mapping],
                             first["coloring"])

    def test_invalid_mapping_falls_back_to_solver(self):
        a = {"id": "a", "n": 3, "edges": [[0, 1], [1, 2]]}
        b = {"id": "b", "n": 3, "edges": [[0, 1], [0, 2], [1, 2]],
             "mapping_from_previous": [0, 0, 2]}
        for mode in ("witness", "hybrid"):
            result = solve_stream([a, b], mode)
            row = result["rows"][1]
            self.assertFalse(row["hit"])
            self.assertTrue(row["solved"])
            self.assertTrue(valid(b, row["coloring"]))
