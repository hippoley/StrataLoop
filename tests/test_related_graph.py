import unittest
from strataloop.related_graph import stream, valid, dsatur, run


class RelatedGraphTests(unittest.TestCase):
    def test_valid_and_invalid(self):
        t={"n":3,"edges":[[0,1],[1,2],[0,2]]}
        self.assertTrue(valid(t,dsatur(t)))
        self.assertFalse(valid(t,[0,0,1]))
        self.assertFalse(valid(t,[True,1,2]))

    def test_reuse_and_repair(self):
        tasks=[{"id":"a","n":3,"edges":[[0,1]]},
               {"id":"b","n":3,"edges":[[0,1]]},
               {"id":"c","n":3,"edges":[[0,1],[0,2],[1,2]]}]
        for mode in ("native","reuse","repair"):
            result=run(tasks,mode,lambda t: self.fail("unnecessary SAT fallback"))
            self.assertEqual(result["completed"],3)
            self.assertTrue(all(valid(t,r["coloring"]) for t,r in zip(tasks,result["rows"])))
            if mode!="native":
                self.assertEqual(result["hits"],1)

    def test_stream(self):
        a=stream(7,"stable")
        self.assertEqual(a,stream(7,"stable"))
        self.assertEqual(len(a),32)
        self.assertLessEqual(len({tuple(e) for e in a[0]["edges"]}^{tuple(e) for e in a[1]["edges"]}),2)
