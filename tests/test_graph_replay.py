import hashlib
import json
import unittest
from strataloop.graph_replay import replay

def enc(x):
    return json.dumps(x,sort_keys=True).encode()

class GraphReplayTests(unittest.TestCase):
    def setUp(self):
        self.tasks=[{"id":"a","n":3,"edges":[[0,1],[1,2],[0,2]]},
                    {"id":"b","n":2,"edges":[[0,1]]}]
        self.policy={"schema":"strataloop.graph-replay.v0.1",
                     "cohort_sha256":hashlib.sha256(enc(self.tasks)).hexdigest()}
        self.rows=[{"id":"a","coloring":[0,1,2]},{"id":"b","coloring":[0,1]}]
    def check(self):
        return replay(enc(self.policy),enc(self.tasks),enc(self.rows))
    def test_valid(self):
        self.assertEqual(self.check()["metrics"],{"completed":2,"total":2,"invalid":0,"missing":0})
        self.assertEqual(self.check()["decision"],"accept")
    def test_invalid_witness(self):
        self.rows[0]["coloring"]=[0,0,2]
        self.assertEqual(self.check()["decision"],"reject")
        self.assertEqual(self.check()["metrics"]["invalid"],1)
    def test_missing(self):
        self.rows.pop()
        self.assertEqual(self.check()["metrics"]["missing"],1)
        self.assertEqual(self.check()["decision"],"reject")
    def test_duplicate(self):
        self.rows.append(self.rows[0])
        self.assertEqual(self.check()["decision"],"invalid")
    def test_cohort_substitution(self):
        self.tasks[0]["edges"]=[]
        self.assertEqual(self.check()["decision"],"incomparable")
    def test_fake_metric(self):
        self.rows[0]["completed"]=999
        self.assertEqual(self.check()["decision"],"invalid")
    def test_boolean_color(self):
        self.rows[0]["coloring"]=[False,1,2]
        self.assertEqual(self.check()["decision"],"reject")
