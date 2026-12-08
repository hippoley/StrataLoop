import hashlib
import unittest
from strataloop.sat_eviction_economics import experiment,traces,MODES

class EvictionEconomicsTests(unittest.TestCase):
    def test_actual_store_trace_and_accounting(self):
        a=b"p cnf 5 1\\n1 0\\n".replace(b"\\n",b"\n")
        b=b"p cnf 6 1\\n1 0\\n".replace(b"\\n",b"\n")
        def native(task,conflicts):
            return {"status":"SAT_VERIFIED","witness":[1]*task["n"]}
        r=experiment(a,hashlib.sha256(a).hexdigest(),b,hashlib.sha256(b).hexdigest(),native)
        self.assertEqual(len(r["rows"]),4)
        for row in r["rows"]:
            self.assertTrue(row["complete"])
            for m in MODES:
                t=row["totals"][m]
                self.assertEqual(t["verified"],len(row["trace"]))
                self.assertEqual(t["hits"]+t["native_calls"]+t["direct_calls"],len(row["trace"]))
                self.assertEqual(t["wall_ns"],t["setup_ns"]+sum(x["wall_ns"] for x in row["records"][m]))
                self.assertEqual(sum(t["hits_by_task"].values()),t["hits"])
                self.assertEqual(t["solver_ns"],sum(x["solver_ns"] for x in row["records"][m]))
                self.assertEqual(t["admissions_skipped"],sum(x["admission_skipped"] for x in row["records"][m]))
        self.assertFalse(r["selection_authorized"])
