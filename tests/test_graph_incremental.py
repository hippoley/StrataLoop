import unittest
from importlib.util import find_spec
from strataloop.graph_incremental import incremental
from strataloop.related_graph import valid

@unittest.skipUnless(find_spec("pysat"),"native SAT extra required")
class GraphIncrementalTests(unittest.TestCase):
    def test_edge_removal_and_reactivation(self):
        tasks=[{"id":"a","n":4,"edges":[[0,1],[0,2],[1,2],[0,3],[1,3]]},
               {"id":"b","n":4,"edges":[[0,1],[0,2],[1,2],[0,3],[2,3]]},
               {"id":"c","n":4,"edges":[[0,1],[0,2],[1,2],[0,3],[1,3]]}]
        r=incremental(tasks)
        self.assertEqual(r["completed"],3)
        self.assertEqual([x["selectors"] for x in r["rows"]],[5,6,6])
        self.assertTrue(all(valid(t,x["coloring"]) for t,x in zip(tasks,r["rows"])))
