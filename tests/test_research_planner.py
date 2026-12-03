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
