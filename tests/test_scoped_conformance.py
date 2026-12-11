import json
import unittest
from pathlib import Path
from strataloop.scoped_sat import verify


class CrossLanguageVectors(unittest.TestCase):
    def test_fixed_vectors(self):
        path = Path(__file__).resolve().parents[1] / "conformance/scoped_sat/vectors.json"
        for v in json.loads(path.read_text()):
            with self.subTest(name=v["name"]):
                context = dict(v["context"])
                context["revoked"] = set(context["revoked"])
                self.assertEqual(verify(v["receipt"], **context), v["expected"])
