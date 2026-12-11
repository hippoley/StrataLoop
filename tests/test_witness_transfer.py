import unittest
from strataloop.witness_transfer import Graph, transfer


class WitnessTransferTests(unittest.TestCase):
    def setUp(self):
        self.source = Graph(4, ((0, 1), (0, 2), (1, 2), (1, 3)))
        self.witness = (0, 1, 2, 0)
        self.mapping = (2, 0, 3, 1)

    def test_renaming(self):
        target = Graph(4, ((0, 2), (2, 3), (0, 3), (0, 1)))
        self.assertEqual(transfer(self.source, target, self.witness, self.mapping),
                         (1, 0, 0, 2))

    def test_subset(self):
        target = Graph(4, ((0, 2),))
        self.assertEqual(transfer(self.source, target, self.witness, self.mapping),
                         (1, 0, 0, 2))

    def test_compatible_added_constraint(self):
        target = Graph(4, ((0, 2), (2, 3), (0, 3), (0, 1), (1, 3)))
        self.assertIsNotNone(transfer(self.source, target, self.witness, self.mapping))

    def test_conflicting_constraint(self):
        target = Graph(4, ((1, 2),))
        self.assertIsNone(transfer(self.source, target, self.witness, self.mapping))

    def test_invalid_mapping_and_witness(self):
        for mapping in ((0, 0, 2, 3), (True, 0, 2, 3), (-1, 0, 2, 3), (0, 1)):
            self.assertIsNone(transfer(self.source, self.source, self.witness, mapping))
        self.assertIsNone(transfer(self.source, self.source, (0, 0, 2, 0), self.mapping))

    def test_invalid_graph(self):
        for edges in (((-1, 2),), ((0, 4),), ((1, 1),), ((0, 1), (0, 1))):
            with self.assertRaises(ValueError):
                Graph(4, edges)

    def test_wrong_universe(self):
        self.assertIsNone(transfer(self.source, Graph(3, ()), self.witness, self.mapping))
