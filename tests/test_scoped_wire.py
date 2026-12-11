import json
import unittest
from pathlib import Path
from strataloop.scoped_sat import verify_wire, MAX_WIRE_BYTES


class ScopedWireTests(unittest.TestCase):
    def test_frozen_wire_vectors(self):
        path = Path(__file__).resolve().parents[1] / "conformance/scoped_sat/wire-vectors.json"
        for v in json.loads(path.read_text()):
            with self.subTest(name=v["name"]):
                self.assertEqual(verify_wire(bytes.fromhex(v["raw_hex"])), v["expected"])

    def test_oversized_and_wrong_type(self):
        self.assertEqual(verify_wire(b" " * (MAX_WIRE_BYTES + 1)), {"decision": "invalid"})
        self.assertEqual(verify_wire("{}"), {"decision": "invalid"})
