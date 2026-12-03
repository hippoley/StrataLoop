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
