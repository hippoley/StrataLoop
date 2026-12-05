import unittest
from strataloop.graph_transfer import graph, valid_coloring


class GraphTransferTests(unittest.TestCase):
    def test_deterministic_and_no_hidden_labels(self):
        t=graph(1,40)
        self.assertEqual(t,graph(1,40))
        self.assertNotIn("hidden",t)
        self.assertEqual(t["n"],120)

    def test_independent_certificate(self):
        t={"n":6,"vertices":2,"edges":[[0,1]]}
        self.assertTrue(valid_coloring(t,[1,0,0,0,1,0]))
        self.assertFalse(valid_coloring(t,[1,0,0,1,0,0]))
        self.assertFalse(valid_coloring(t,[1,1,0,0,1,0]))
