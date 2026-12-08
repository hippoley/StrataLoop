import unittest

from strataloop.meta_task_fanout import run_meta_task_fanout



def unit_clause_solver(task, conflicts, solver_name):
    values = [None] * task["n"]
    for clause in task["clauses"]:
        if len(clause) == 1:
            literal = clause[0]
            index = abs(literal) - 1
            value = int(literal > 0)
            if values[index] is not None and values[index] != value:
                return {"status": "UNSAT_UNVERIFIED", "witness": None}
            values[index] = value
    witness = [0 if value is None else value for value in values]
    return {"status": "SAT_VERIFIED", "witness": witness}


class MetaTaskFanoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = run_meta_task_fanout(solver=unit_clause_solver)

    def test_same_contract_fans_out_to_three_independent_domains(self):
        result = self.result

        self.assertTrue(result["complete"])
        self.assertTrue(result["same_framework_artifact_for_all_domains"])
        self.assertTrue(result["independent_cohort_digests"])
        self.assertTrue(result["distinct_grader_revisions"])
        self.assertFalse(result["rsi_verified"])

        branches = {item["domain"]: item for item in result["branches"]}
        self.assertEqual(
            set(branches),
            {"sat", "graph-coloring", "agent-action-evidence"},
        )
        for branch in branches.values():
            self.assertTrue(branch["complete"])
            self.assertEqual(branch["status"], "completed")
            self.assertEqual(branch["metric_value"], 1.0)
            self.assertEqual(
                branch["input_artifact_sha256"],
                result["framework_artifact_sha256"],
            )

    def test_sat_and_graph_are_certificate_replay_not_execution_proof(self):
        result = self.result
        branches = {item["domain"]: item["result"] for item in result["branches"]}
        self.assertIn("not execution proof", branches["sat"]["scope"])
        self.assertEqual(branches["graph-coloring"]["decision"], "accept")
        self.assertIn("not_execution_proof", branches["graph-coloring"]["scope"])

    def test_agent_branch_uses_real_pinned_probe_and_metrics_only_scope(self):
        result = self.result
        agent = next(
            item["result"]
            for item in result["branches"]
            if item["domain"] == "agent-action-evidence"
        )
        self.assertEqual(agent["source_probe_id"], "nluslot-public-dev-probe-002")
        self.assertEqual(agent["decision"], "accept")
        self.assertEqual(agent["scope"], "baseline_bytes_bound_reported_metrics_only")
        self.assertFalse(agent["production_promoted"])


if __name__ == "__main__":
    unittest.main()
