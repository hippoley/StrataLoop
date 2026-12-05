import unittest
from strataloop.research_planner import plan_verified


def evidence(status="historical_only", avoided=None):
    return {"decision":{"status":status,"execution_authorized":False,
                        "avoid_repeating":["bounded","proposal","vf2pp"] if avoided is None else avoided},
            "receipt":{"source_revision":"a"*40,"execution_authorized":False}}


class ResearchPlannerTests(unittest.TestCase):
    def test_negative_evidence_defers_repetition(self):
        p=plan_verified(evidence(),12)
        self.assertEqual([r["id"] for r in p["items"] if r["state"]=="defer"],
                         ["bounded","proposal","vf2pp"])
        self.assertEqual([r["id"] for r in p["items"] if r["state"]=="proposed"],
                         ["external_hardness"])
        self.assertEqual(p["allocated_units"],12)
        self.assertFalse(p["execution_authorized"])

    def test_budget_conservation(self):
        for b in (0,5,6,12,18,24,30,100):
            p=plan_verified(evidence(),b)
            self.assertEqual(p["allocated_units"]+p["remaining_units"],b)
            self.assertEqual(sum(r["units"] for r in p["items"]),p["allocated_units"])

    def test_stale_evidence_cannot_defer_or_allocate(self):
        p=plan_verified(evidence("stale"),30)
        self.assertEqual(p["items"][0]["id"],"refresh_evidence")
        self.assertEqual(p["allocated_units"],0)

    def test_unknown_is_not_rejection(self):
        p=plan_verified(evidence(avoided=[]),0)
        self.assertEqual([r["state"] for r in p["items"][:3]],["unknown"]*3)

    def test_reject_bad_budget_and_execution_grant(self):
        for value in (-1,True,1.5,10001):
            with self.assertRaises(ValueError):
                plan_verified(evidence(),value)
        e=evidence()
        e["decision"]["execution_authorized"]=True
        with self.assertRaises(ValueError):
            plan_verified(e,12)

    def test_deterministic_plan(self):
        self.assertEqual(plan_verified(evidence(),30),plan_verified(evidence(),30))


class ClauseResearchPlannerTests(unittest.TestCase):
    def fixture(self):
        from strataloop.clause_evidence import ARCHIVE_SHA,CNF_SHA,REVISION
        return {"schema":"strataloop.clause-evidence.v1","archive_sha256":ARCHIVE_SHA,
                "source_sha256":CNF_SHA,"source_revision":REVISION,
                "target_formula_sha256":"74a503b282142e4f5dc0baee5e081d9d768802734865631f8175eb01ea6e73c1",
                "verified_certificates":33,"verified_clause_acceptances":128,
                "execution_authorized":False,"rsi_verified":False,"timing_remeasured":False,
                "research_hint":"defer_first32_replay"}

    def test_historical_repeat_deferral(self):
        from strataloop.research_planner import plan_clause_verified
        p=plan_clause_verified(self.fixture(),16)
        self.assertEqual(p["items"][0]["state"],"defer")
        self.assertEqual(p["historical_repeat_reference_units"],16)
        self.assertEqual([x["id"] for x in p["items"] if x["state"]=="proposed"],["sat_witness_miss"])
        self.assertFalse(p["research_savings_measured"])

    def test_budget_conservation(self):
        from strataloop.research_planner import plan_clause_verified
        for b in (0,5,6,15,16,22,100):
            p=plan_clause_verified(self.fixture(),b)
            self.assertEqual(p["allocated_units"]+p["remaining_units"],b)
            self.assertEqual(sum(x["units"] for x in p["items"]),p["allocated_units"])

    def test_unknown_is_not_rejection(self):
        from strataloop.research_planner import plan_clause_verified
        e=self.fixture()
        e["research_hint"]="unknown"
        p=plan_clause_verified(e,0)
        self.assertEqual(p["items"][0]["state"],"unknown")
        self.assertEqual(p["historical_repeat_reference_units"],0)

    def test_reject_changed_scope_and_authority(self):
        from strataloop.research_planner import plan_clause_verified
        for k,v in (("target_formula_sha256","0"*64),("source_revision","0"*40),
                    ("execution_authorized",True),("rsi_verified",True),
                    ("timing_remeasured",True),("verified_certificates",32)):
            e=self.fixture()
            e[k]=v
            with self.subTest(field=k),self.assertRaises(ValueError):
                plan_clause_verified(e,16)

    def test_unknown_repeat_can_compete(self):
        from strataloop.research_planner import plan_clause_verified
        e=self.fixture()
        e["research_hint"]="unknown"
        p=plan_clause_verified(e,16)
        self.assertEqual(p["items"][0]["state"],"proposed")
        self.assertEqual(p["items"][0]["units"],16)
        self.assertEqual(p["items"][0]["evidence_state"],"unknown")

    def test_shared_candidate_order_comparison(self):
        from strataloop.research_planner import compare_clause_allocation
        p=compare_clause_allocation(self.fixture(),16)
        self.assertEqual(len(p["orders"]),6)
        self.assertEqual(p["changed_orders"],2)
        self.assertEqual(p["changed_vs_deduplication"],0)
        for row in p["orders"]:
            for arm in ("blind","deduplicated","inherited"):
                r=row[arm]
                self.assertEqual(r["repeat_units"]+r["novel_units"]+r["remaining_units"],16)
            self.assertEqual(row["inherited"]["repeat_units"],0)
        self.assertFalse(p["research_savings_measured"])

    def test_no_treatment_effect_without_negative_evidence(self):
        from strataloop.research_planner import compare_clause_allocation
        e=self.fixture()
        e["research_hint"]="unknown"
        for budget in (0,6,16,22,38):
            p=compare_clause_allocation(e,budget)
            self.assertEqual(p["changed_orders"],0)

    def test_order_must_be_shared_and_complete(self):
        from strataloop.research_planner import allocate_clause_candidates
        with self.assertRaises(ValueError):
            allocate_clause_candidates(16,False,["sat_witness_miss"]*3)

    def test_negative_evidence_does_not_beat_exact_deduplication(self):
        from strataloop.research_planner import compare_clause_allocation
        for b in range(39):
            p=compare_clause_allocation(self.fixture(),b)
            self.assertEqual(p["changed_vs_deduplication"],0)
            self.assertEqual(p["incremental_research_value"],"not_demonstrated")

    def test_explicit_order_outcomes(self):
        from strataloop.research_planner import compare_clause_allocation
        p=compare_clause_allocation(self.fixture(),16)
        changed=[r["order"] for r in p["orders"] if r["blind"]!=r["inherited"]]
        self.assertEqual(len(changed),2)
        self.assertTrue(all(r[0]=="repeat_first32_replay" for r in changed))
