import unittest

from strataloop.environment_chain import EnvironmentArtifact
from strataloop.multiround_chain_experiment import (
    build_task_stream,
    run_trial,
    run_chain_trial,
)


def unit_clause_solver(task, conflicts, solver_name):
    """Deterministic test double: derive the assignment from the CNF's unit clauses."""
    values = [None] * task["n"]
    for clause in task["clauses"]:
        if len(clause) != 1:
            continue
        literal = clause[0]
        index = abs(literal) - 1
        value = int(literal > 0)
        if values[index] is not None and values[index] != value:
            return {"status": "UNSAT_UNVERIFIED", "witness": None}
        values[index] = value
    witness = [0 if value is None else value for value in values]
    return {"status": "SAT_VERIFIED", "witness": witness}


class MultiRoundChainExperimentTests(unittest.TestCase):
    def test_three_stage_chain_transfers_state_and_audits_targets(self):
        result = run_trial(
            seed=1201,
            target_count=4,
            variables=12,
            solver=unit_clause_solver,
        )
        chain = result["chain"]
        persistent = result["persistent"]
        direct = result["direct"]

        self.assertTrue(chain["complete"])
        self.assertTrue(persistent["audit_passed"])
        self.assertEqual(persistent["solver_calls"], 1)
        self.assertEqual(persistent["memory_hits"], 4)
        self.assertTrue(chain["audit_passed"])
        self.assertEqual(len(chain["stages"]), 3)
        self.assertEqual(
            [stage["environment_id"] for stage in chain["stages"]],
            [
                "sat-source-discovery",
                "sat-target-transfer",
                "sat-independent-audit",
            ],
        )
        self.assertEqual(chain["memory_hits"], 4)
        self.assertEqual(chain["solver_calls"], 1)
        self.assertEqual(direct["solver_calls"], 5)
        self.assertEqual(result["comparison"]["solver_calls"]["direct"], 5)
        self.assertEqual(result["comparison"]["solver_calls"]["persistent"], 1)
        self.assertEqual(result["comparison"]["solver_calls"]["portable_chain"], 1)
        self.assertEqual(result["comparison"]["memory_hits"]["persistent"], 4)
        self.assertEqual(result["comparison"]["memory_hits"]["portable_chain"], 4)
        self.assertEqual(direct["verified"], 5)
        self.assertTrue(direct["audit_passed"])
        self.assertEqual(direct["task_count"], 5)
        self.assertTrue(all(row["memory_hits"] == 1 for row in chain["target_results"]))
        self.assertTrue(all(row["solver_calls"] == 0 for row in chain["target_results"]))

        self.assertEqual(
            chain["stages"][0]["output_artifact_sha256"],
            chain["stages"][1]["input_artifact_sha256"],
        )
        self.assertEqual(
            chain["stages"][1]["output_artifact_sha256"],
            chain["stages"][2]["input_artifact_sha256"],
        )
        self.assertFalse(chain["rsi_verified"])
        compact = result["compact_chain"]
        self.assertTrue(compact["complete"])
        self.assertTrue(compact["audit_passed"])
        self.assertEqual(compact["solver_calls"], chain["solver_calls"])
        self.assertEqual(compact["memory_hits"], chain["memory_hits"])
        self.assertEqual(compact["handoff_mode"], "content_addressed")
        self.assertLess(compact["handoff_payload_bytes"], chain["handoff_payload_bytes"])

    def test_tampered_target_digest_stops_before_audit(self):
        task_stream = build_task_stream(seed=1301, target_count=2, variables=8)
        task_stream["targets"][0]["raw_cnf"] += "c tampered after digest\n"
        result = run_chain_trial(task_stream, solver=unit_clause_solver)

        self.assertFalse(result["complete"])
        self.assertFalse(result["audit_passed"])
        self.assertEqual(len(result["stages"]), 2)
        self.assertEqual(result["stages"][1]["status"], "invalid_deliverable")
        self.assertIsNone(result["stages"][1]["output_artifact_sha256"])

    def test_task_stream_does_not_expose_planted_assignment(self):
        stream = build_task_stream(seed=1409, target_count=3, variables=12)
        serialized = repr(stream)
        self.assertNotIn("planted_witness", serialized)
        self.assertNotIn("hidden_assignment", serialized)
        self.assertEqual(len(stream["targets"]), 3)
        self.assertTrue(all("raw_cnf" in task and "sha256" in task for task in stream["targets"]))


    def test_mixed_transfer_rejects_incompatible_memory_then_learns_new_family(self):
        result = run_trial(
            seed=1501,
            target_count=4,
            variables=12,
            solver=unit_clause_solver,
            regime="mixed_transfer",
        )
        chain = result["chain"]
        persistent = result["persistent"]
        direct = result["direct"]

        self.assertTrue(chain["complete"])
        self.assertTrue(chain["audit_passed"])
        self.assertTrue(persistent["audit_passed"])
        self.assertTrue(direct["audit_passed"])
        self.assertEqual(chain["memory_hits"], 3)
        self.assertEqual(chain["solver_calls"], 2)  # source solve + one safe fallback
        self.assertEqual(direct["solver_calls"], 5)
        self.assertEqual(persistent["solver_calls"], 2)

        targets = chain["target_results"]
        self.assertEqual([row["memory_hits"] for row in targets], [1, 0, 1, 1])
        self.assertEqual([row["solver_calls"] for row in targets], [0, 1, 0, 0])
        self.assertEqual(
            [item["expected"] for item in chain["expected_transfer"]],
            [
                "source_family",
                "new_family_fallback",
                "source_family",
                "learned_family_reuse",
            ],
        )
        diagnostics = chain["transfer_diagnostics"]
        self.assertEqual(diagnostics["source_family_hits"], 2)
        self.assertEqual(diagnostics["new_family_fallbacks"], 1)
        self.assertEqual(diagnostics["learned_family_reuses"], 1)
        self.assertEqual(diagnostics["unexpected_source_family_fallbacks"], 0)
        self.assertEqual(diagnostics["missed_learned_family_reuses"], 0)
        self.assertEqual(diagnostics["false_memory_hits_on_new_family"], 0)
        self.assertEqual(chain["stages"][1]["metric_value"], 0.75)
        self.assertFalse(chain["rsi_verified"])


    def test_unrelated_transfer_is_a_negative_control_with_safe_fallback(self):
        result = run_trial(
            seed=1701,
            target_count=4,
            variables=12,
            solver=unit_clause_solver,
            regime="unrelated_transfer",
        )
        chain = result["chain"]
        self.assertTrue(chain["complete"])
        self.assertTrue(chain["audit_passed"])
        self.assertTrue(result["direct"]["audit_passed"])
        self.assertTrue(result["persistent"]["audit_passed"])
        self.assertEqual(chain["memory_hits"], 0)
        self.assertEqual(chain["solver_calls"], 5)
        self.assertEqual(result["direct"]["solver_calls"], 5)
        self.assertEqual(result["persistent"]["solver_calls"], 5)
        self.assertEqual(chain["stages"][1]["metric_value"], 0.0)
        self.assertEqual(
            [item["expected"] for item in chain["expected_transfer"]],
            ["unrelated_family_fallback"] * 4,
        )
        diagnostics = chain["transfer_diagnostics"]
        self.assertEqual(diagnostics["unrelated_family_fallbacks"], 4)
        self.assertEqual(diagnostics["false_memory_hits_on_unrelated_family"], 0)

    def test_content_addressed_handoff_rejects_tampered_task_digest(self):
        task_stream = build_task_stream(seed=1801, target_count=3, variables=12)
        task_stream["targets"][0]["sha256"] = "0" * 64
        result = run_chain_trial(
            task_stream,
            solver=unit_clause_solver,
            handoff_mode="content_addressed",
        )
        self.assertFalse(result["complete"])
        self.assertFalse(result["audit_passed"])
        self.assertEqual(len(result["stages"]), 2)
        self.assertEqual(result["stages"][1]["status"], "invalid_deliverable")

    def test_evaluation_labels_are_not_in_environment_input_artifact(self):
        stream = build_task_stream(
            seed=1601,
            target_count=4,
            variables=12,
            regime="mixed_transfer",
        )
        result = run_chain_trial(stream, solver=unit_clause_solver)
        payload = {
            key: value for key, value in stream.items()
            if key != "evaluation_labels"
        }
        expected = EnvironmentArtifact.create(
            artifact_id=f"sat-stream:{stream['parameters']['seed']}",
            kind="sat-task-stream",
            schema_version="v1",
            producer_environment="multiround-chain-fixture",
            payload=payload,
        )
        self.assertEqual(
            result["stages"][0]["input_artifact_sha256"],
            expected.artifact_sha256,
        )
        self.assertEqual(len(stream["evaluation_labels"]), 4)


if __name__ == "__main__":
    unittest.main()
