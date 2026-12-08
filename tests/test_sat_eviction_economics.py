import hashlib
import unittest
from strataloop.sat_eviction_economics import experiment,traces,MODES,summarize_repeats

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

    def test_paired_repeat_summary_retains_outliers_and_incomplete_coverage(self):
        reports=[]
        for i,delta in enumerate((10,20,-1000)):
            rows=[]
            for name,trace in traces().items():
                totals={m:{"wall_ns":2000,"verified":len(trace)} for m in MODES}
                totals["direct_gate"]["wall_ns"]=2000-delta
                rows.append({"regime":name,"trace":trace,"totals":totals})
            reports.append({"trial":i,"rows":rows})
        result=summarize_repeats(reports)["regimes"]["hot_shift"]["cost_gate_vs_direct_gate"]
        self.assertEqual(result["paired_saving_ns"],[10,20,-1000])
        self.assertEqual(result["median_saving_ns"],10)
        self.assertEqual(result["wins"],2)
        reports[1]["rows"][0]["totals"]["direct_gate"]["verified"]=0
        result=summarize_repeats(reports)["regimes"]["hot_shift"]["cost_gate_vs_direct_gate"]
        self.assertIsNone(result["median_saving_ns"])
        self.assertFalse(result["complete"])
