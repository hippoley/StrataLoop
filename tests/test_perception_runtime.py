import unittest
import hashlib
from strataloop.perception_runtime import PerceptionRuntime
from strataloop.perception_counterexample import row

def raw(n,clauses):
    b=("p cnf %d %d\n"%(n,len(clauses))+"".join(" ".join(map(str,c))+" 0\n" for c in clauses)).encode()
    return b,hashlib.sha256(b).hexdigest()

class RuntimeTests(unittest.TestCase):
    def test_runtime_conflict_triggers_research(self):
        def solver(task,conflicts,solver_name):
            return {"status":"SAT_VERIFIED","witness":[0,1]}
        k=PerceptionRuntime(solver)
        from unittest.mock import patch
        with patch("strataloop.multiround_kernel.perf_counter_ns",side_effect=range(0,1000000,1000)):
            a=k.run(*raw(2,[[1,2]]),budget=4)
            b=k.run(*raw(2,[[-1, -2]]),budget=4)
        self.assertFalse(a["research_needed"])
        self.assertTrue(b["research_needed"])
        self.assertEqual(len(k.rows),2)

    def test_rule_only_skips_probe(self):
        k=PerceptionRuntime()
        k.rule={"constant":False}
        result=k.run(*raw(2,[[-1]]),budget=3)
        self.assertEqual(result["status"],"SAT_VERIFIED")
        self.assertNotIn("constant_one",[e["action"] for e in result["events"]])

    def test_research_rejects_overlap_and_reports_cost(self):
        from unittest.mock import patch
        def solver(task,conflicts,solver_name):
            return {"status":"UNRESOLVED","witness":None}
        k=PerceptionRuntime(solver)
        k.rows=[row(2,[[1,2]]),row(2,[[-1,-2]])]
        val=[row(3,[[1,3]]),row(3,[[-1,-3]])]
        audit=[row(4,[[1,4]]),row(4,[[-1,-4]])]
        with self.assertRaises(ValueError):
            k.investigate(val,audit,[raw(2,[[1,2]])])
        result=k.investigate(val,audit,[raw(5,[[1,5]]),raw(5,[[-1,-5]])])
        self.assertIn("research_ns",result)
        self.assertFalse(result["rsi_verified"])
        self.assertEqual(k.research_attempts,1)


    def test_shadow_probe_exposes_wrong_skip_and_rolls_back(self):
        def solver(task,conflicts,solver_name):
            return {"status":"SAT_VERIFIED","witness":[1,0]}
        k=PerceptionRuntime(solver,shadow_interval=1)
        k.rule={"constant":False}
        r=k.run(*raw(2,[[1]]),budget=3)
        self.assertTrue(r["shadow_probe"])
        self.assertTrue(r["rolled_back"])
        self.assertIsNone(k.rule)
        self.assertEqual(k.rollbacks,1)
        self.assertTrue(k.rows[0]["label"])
        self.assertEqual(r["shadow_total_ns"],r["shadow_ns"])
        self.assertEqual(r["status"],"SAT_VERIFIED")

    def test_research_dedup_and_fork_isolation(self):
        k=PerceptionRuntime()
        k.rows=[row(2,[[1,2]]),row(2,[[-1,-2]])]
        k.kernel.memory=[[1,0]]
        fork=k._fork()
        fork.memory[0][0]=0
        self.assertEqual(k.kernel.memory,[[1,0]])
        k.last_study=k._study_key()
        result=k.investigate([row(3,[[1]])],[row(4,[[1]])],[raw(5,[[1]])])
        self.assertEqual(result["status"],"NO_NEW_EVIDENCE")
        self.assertEqual(k.research_attempts,0)

    def test_deployment_exclusion_is_preserved_in_active_search(self):
        from strataloop.perception_counterexample import evolve,identity
        train=[row(2,[[1,2]]),row(2,[[-1,-2]])]
        val=[row(3,[[1]])]
        audit=[row(4,[[1]])]
        held=identity(row(2,[[1,2],[]])["task"])
        r=evolve(train,val,audit,extra_excluded=[held])
        for h in r["history"]:
            self.assertNotIn(held,[identity(p["observation"]["task"]) for p in h["search"]["probes"]])


    def test_repeated_study_accounts_for_full_runtime_and_rejects_unpaid_cost(self):
        def solver(task,conflicts,solver_name):
            return {"status":"UNRESOLVED","witness":None}
        k=PerceptionRuntime(solver,shadow_interval=1)
        k.rows=[row(2,[[1,2]]),row(2,[[-1,-2]])]
        result=k.investigate([row(3,[[1,3]]),row(3,[[-1,-3]])],
                             [row(4,[[1,4]]),row(4,[[-1,-4]])],
                             [raw(5,[[1,5]]),raw(5,[[-1,-5]])])
        self.assertEqual(len(result["trials"]),3)
        self.assertGreaterEqual(result["study_total_ns"],result["research_ns"])
        self.assertFalse(result["promoted"])
        self.assertIsNone(k.rule)
        for trial in result["trials"]:
            self.assertIn("shadow_ns",trial)
            self.assertIn("candidate_rollbacks",trial)


    def test_prospective_ledger_rejects_reuse_and_never_auto_promotes(self):
        from strataloop.perception_counterexample import identity
        k=PerceptionRuntime()
        candidate=PerceptionRuntime()
        candidate.rule={"constant":True}
        k.pending={"challenger":candidate,"incumbent":None,
                   "blocked":{identity(row(2,[[1]])["task"])},
                   "remaining":1,"horizon":1,"net_ns":-1000000000,
                   "study_ns":1000000000,"evidence_key":"test"}
        with self.assertRaises(ValueError):
            k.prospective_step(*raw(2,[[1]]))
        result=k.prospective_step(*raw(2,[[2]]))
        self.assertEqual(result["remaining"],0)
        self.assertFalse(result["promoted"])
        self.assertFalse(result["rsi_verified"])
        self.assertIsNone(k.rule)
        self.assertIsNone(k.pending)

    def test_prospective_incumbent_change_invalidates_study(self):
        k=PerceptionRuntime()
        k.pending={"incumbent":None}
        k.rule={"constant":True}
        result=k.prospective_step(*raw(2,[[1]]))
        self.assertEqual(result["status"],"INCUMBENT_CHANGED")
        self.assertIsNone(k.pending)


    def test_completed_study_retains_review_without_authorizing_rule(self):
        k=PerceptionRuntime()
        challenger=PerceptionRuntime()
        challenger.rule={"constant":True}
        k.pending={"challenger":challenger,"incumbent":None,"blocked":set(),
                   "remaining":1,"horizon":1,"net_ns":-10**9,"study_ns":10**9,
                   "evidence_key":"test","ledger":[],"budget":4,"conflicts":20000}
        with self.assertRaises(ValueError):
            k.prospective_step(*raw(2,[[1]]),budget=3)
        result=k.prospective_step(*raw(2,[[1]]))
        review=result["review"]
        self.assertEqual(review["candidate_rule"],{"constant":True})
        self.assertEqual(len(review["observations"]),1)
        self.assertEqual(review["observations"][0]["input_sha256"],raw(2,[[1]])[1])
        self.assertFalse(review["execution_authorized"])
        self.assertFalse(review["timing_authenticated"])
        self.assertIsNone(k.rule)
        self.assertIsNone(k.pending)
        self.assertEqual(k.last_review,review)


    def test_runtime_export_consumed_without_solver_or_fabricated_certificates(self):
        import json
        from strataloop.prospective_sat_review import audit
        def solver(task,conflicts,solver_name):
            raise AssertionError("constant witness should resolve both arms")
        k=PerceptionRuntime(solver)
        candidate=PerceptionRuntime(solver)
        candidate.rule={"constant":True}
        a,sha=raw(2,[[1]])
        b,sha2=raw(2,[[2]])
        study="a"*64
        # Inject a frozen study to test the export boundary, not research
        # eligibility or a positive economic result.
        k.pending={"challenger":candidate,"incumbent":None,"blocked":set(),
                   "remaining":2,"horizon":2,"net_ns":-10**15,
                   "study_ns":10**15,"evidence_key":study,"ledger":[],
                   "budget":4,"conflicts":20000}
        policy={"schema":"strataloop.prospective-policy.v1","study_key":study,
                "horizon":2,"input_sha256":[sha,sha2],"study_ns":10**15,
                "candidate_rule":{"constant":True},"incumbent_rule":None}
        policy_raw=json.dumps(policy).encode()
        k.bind_consumer_policy(policy_raw)
        with self.assertRaises(ValueError):
            k.bind_consumer_policy(policy_raw)
        with self.assertRaises(ValueError):
            k.prospective_step(b,sha2)
        self.assertIsNone(k.prospective_step(a,sha)["certificates"])
        end=k.prospective_step(b,sha2)
        result=audit(policy_raw,json.dumps(end["review"]).encode(),
                     json.dumps(end["certificates"]).encode(),{sha:a,sha2:b})
        self.assertEqual(result["decision"],"rejected")
        self.assertEqual(result["verified_witnesses"],4)
        self.assertFalse(result["execution_authorized"])
        self.assertIsNone(k.rule)
        end["certificates"]["pairs"][0]["candidate_witness"]=[0,0]
        self.assertEqual(audit(policy_raw,json.dumps(end["review"]).encode(),
                         json.dumps(end["certificates"]).encode(),{sha:a,sha2:b})["decision"],"invalid")
        self.assertEqual(k.last_certificates["pairs"][0]["candidate_witness"],[1,1])
