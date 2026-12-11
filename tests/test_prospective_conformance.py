import json
import unittest
from pathlib import Path
from strataloop.prospective_review import check,check_wire

class ProspectiveConformance(unittest.TestCase):
    def test_shared_vectors(self):
        path=Path(__file__).resolve().parents[1]/"conformance/prospective/vectors.json"
        for v in json.loads(path.read_text()):
            with self.subTest(name=v["name"]):
                result=check(json.dumps(v["policy"]).encode(),json.dumps(v["review"]).encode())
                self.assertEqual({k:result[k] for k in v["expected"]},v["expected"])
                self.assertFalse(result["execution_authorized"])
                self.assertFalse(result["rsi_verified"])

    def test_shared_wire_vectors(self):
        path=Path(__file__).resolve().parents[1]/"conformance/prospective/wire-vectors.json"
        for v in json.loads(path.read_text()):
            with self.subTest(name=v["name"]):
                result=check_wire(v["policy"].encode(),v["review"].encode())
                self.assertEqual({k:result[k] for k in v["expected"]},v["expected"])
                self.assertFalse(result["execution_authorized"])
