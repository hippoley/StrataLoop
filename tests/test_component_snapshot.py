import json
import unittest
from strataloop.component_composition import ComponentStore, components
from strataloop.component_snapshot import dump, load
from strataloop.component_lifetime import workload
from strataloop.witness_transfer import Graph


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.graph=Graph(3,((0,1),(1,2)))
        self.store=ComponentStore()
        self.store.put(self.graph,[0,1,0])

    def test_roundtrip(self):
        restored=load(dump(self.store))
        self.assertEqual(restored.get(self.graph),(0,1,0))
        self.assertEqual(dump(restored),dump(self.store))

    def test_invalid_certificate(self):
        doc=json.loads(dump(self.store))
        doc["entries"][0]["colors"]=[0,0,0]
        with self.assertRaises(ValueError):
            load(json.dumps(doc).encode())

    def test_duplicate_component(self):
        doc=json.loads(dump(self.store))
        doc["entries"]*=2
        with self.assertRaises(ValueError):
            load(json.dumps(doc).encode())

    def test_wrong_schema_and_duplicate_field(self):
        for payload in (b'{"schema":"bad","entries":[]}',
                        b'{"schema":"bad","schema":"bad","entries":[]}'):
            with self.assertRaises(ValueError):
                load(payload)

    def test_capacity_zero(self):
        self.assertIsNone(load(dump(self.store),0).get(self.graph))

    def test_workload_connectivity_and_repeatability(self):
        for regime,count in (("related",5),("independent",5),("connected",1)):
            tasks=workload(8911,regime,turns=4)
            self.assertEqual(tasks,workload(8911,regime,turns=4))
            for task in tasks:
                graph=Graph(task["n"],tuple(tuple(e) for e in task["edges"]))
                self.assertEqual(len(components(graph)),count)
