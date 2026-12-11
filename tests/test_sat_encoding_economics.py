import unittest
from strataloop.sat_encoding_economics import reencode,measure
from strataloop.external_dimacs import verify

class SatEncodingEconomicsTests(unittest.TestCase):
    def setUp(self):
        self.task={"n":3,"clauses":[[1,-2],[2,3],[-3]],"sha256":"fixture"}
        self.target,self.mapping=reencode(self.task,72101)
        self.witness=[1,1,0]

    def test_known_and_discovered_do_not_solve_on_hit(self):
        def forbidden(_):
            self.fail("unexpected fallback")
        for mode in ("known","discovered"):
            r=measure(self.task,self.target,self.witness,self.mapping,mode,solver=forbidden)
            self.assertEqual(r["reuse"],"HIT")
            self.assertTrue(verify(self.target,r["witness"]))

    def test_matcher_miss_pays_fallback(self):
        from strataloop.scoped_sat import transfer_encoding_witness
        model=transfer_encoding_witness(3,self.task["clauses"],self.target["clauses"],self.mapping,self.witness)["witness"]
        calls=[]
        def solver(target):
            calls.append(target)
            return {"status":"SAT_VERIFIED","witness":model}
        r=measure(self.task,self.target,self.witness,self.mapping,"discovered",solver=solver,
                  matcher=lambda *_:{"status":"NOT_PROVEN","mapping":None})
        self.assertEqual(calls,[self.target])
        self.assertTrue(r["fallback"])
        self.assertEqual(r["reuse"],"MISS")

    def test_forged_solver_witness_rejected(self):
        with self.assertRaises(ValueError):
            measure(self.task,self.target,self.witness,self.mapping,"native",
                    solver=lambda _:{"status":"SAT_VERIFIED","witness":[0,0,0]})

    def test_different_dimensions_do_not_attempt_mapping(self):
        target={"n":2,"clauses":[[1]],"sha256":"other"}
        def forbidden(*_):
            self.fail("matcher called across dimensions")
        r=measure(self.task,target,self.witness,None,"discovered",
                  solver=lambda _:{"status":"SAT_VERIFIED","witness":[1,0]},matcher=forbidden)
        self.assertTrue(r["fallback"])
        self.assertEqual(r["reuse"],"MISS")

    def test_incomplete_arm_does_not_erase_valid_whole_batch_pairs(self):
        from strataloop.sat_encoding_economics import coverage_comparison,STRONG_MODES
        rows=[{"seed":i,"regime":"reencoded","arms":{m:{"status":"SAT_VERIFIED","elapsed_ns":100 if m.startswith("native") else 20} for m in STRONG_MODES}} for i in range(2)]
        rows[0]["arms"]["native_g4"]["status"]="UNRESOLVED"
        r=coverage_comparison(rows,50)
        self.assertFalse(r["all_arms_complete"])
        self.assertIsNone(r["whole_batch_pairs"]["native_g4"]["cold_saving_ns"])
        self.assertEqual(r["whole_batch_pairs"]["native_m22"]["cold_saving_ns"],110)
        self.assertEqual(len(r["unresolved_rows"]),1)
        self.assertFalse(r["selection_authorized"])

    def test_incomplete_discovered_disables_all_savings(self):
        from strataloop.sat_encoding_economics import coverage_comparison,STRONG_MODES
        rows=[{"seed":1,"regime":"independent_source","arms":{m:{"status":"SAT_VERIFIED","elapsed_ns":100} for m in STRONG_MODES}}]
        rows[0]["arms"]["discovered"]["status"]="UNRESOLVED"
        r=coverage_comparison(rows,50)
        self.assertTrue(all(p["cold_saving_ns"] is None for p in r["whole_batch_pairs"].values()))


class PortfolioTests(unittest.TestCase):
    def test_shared_budget_and_early_stop(self):
        from strataloop.sat_encoding_economics import portfolio
        task={"n":1,"clauses":[[1]]}
        calls=[]
        def solver(task,conflicts,solver_name):
            calls.append((solver_name,conflicts))
            success=solver_name=="m22"
            return {"status":"SAT_VERIFIED" if success else "UNRESOLVED",
                    "witness":[1] if success else None,"solver_stats":{"conflicts":2}}
        r=portfolio(task,conflicts=12,solver=solver)
        self.assertEqual(calls,[("g3",4),("m22",5)])
        self.assertEqual(r["observed_conflicts"],4)
        self.assertFalse(r["budget_overshot"])

    def test_overshoot_stops_further_attempts(self):
        from strataloop.sat_encoding_economics import portfolio
        calls=[]
        def solver(task,conflicts,solver_name):
            calls.append(solver_name)
            return {"status":"UNRESOLVED","witness":None,"solver_stats":{"conflicts":13}}
        r=portfolio({"n":1,"clauses":[[1]]},conflicts=12,solver=solver)
        self.assertEqual(calls,["g3"])
        self.assertTrue(r["budget_overshot"])

    def test_full_portfolio_is_explicitly_more_expensive(self):
        from strataloop.sat_encoding_economics import portfolio
        def solver(task,conflicts,solver_name):
            return {"status":"UNRESOLVED","witness":None,"solver_stats":{"conflicts":conflicts}}
        r=portfolio({"n":1,"clauses":[[1]]},conflicts=12,full=True,solver=solver)
        self.assertEqual(r["total_conflict_budget"],36)
        self.assertEqual(r["observed_conflicts"],36)
        self.assertEqual(len(r["portfolio_attempts"]),3)
