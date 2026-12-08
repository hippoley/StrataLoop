import hashlib
import unittest

from strataloop.environment_chain import (
    EnvironmentArtifact,
    EnvironmentSpec,
    MetricDirection,
    ResearchMove,
    StageExecution,
    StageStatus,
    frontier_score,
    run_chain,
    run_fanout,
    summarize_result_transitions,
)


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def spec(
    environment_id,
    *,
    domain="sat",
    input_kind="seed",
    input_schema="v1",
    output_kind="candidate",
    output_schema="v1",
    baseline=0.0,
    frontier=1.0,
    direction=MetricDirection.HIGHER_IS_BETTER,
    cohort="cohort-a",
    budget_ns=100,
):
    return EnvironmentSpec(
        environment_id=environment_id,
        domain=domain,
        input_kind=input_kind,
        input_schema_version=input_schema,
        output_kind=output_kind,
        output_schema_version=output_schema,
        metric_name="quality",
        baseline=baseline,
        frontier=frontier,
        direction=direction,
        cohort_sha256=digest(cohort),
        evaluator_revision="evaluator-v1",
        grader_sha256=digest("grader-v1"),
        environment_revision="env-v1",
        budget_ns=budget_ns,
    )


class EnvironmentChainTests(unittest.TestCase):
    def setUp(self):
        self.seed = EnvironmentArtifact.create(
            artifact_id="seed-1",
            kind="seed",
            schema_version="v1",
            producer_environment="fixture",
            payload={"formula": "f0", "source": "fixture"},
        )

    def test_frontier_score_supports_both_directions_and_clips(self):
        self.assertEqual(
            frontier_score(15, 10, 20, MetricDirection.HIGHER_IS_BETTER), 0.5
        )
        self.assertEqual(
            frontier_score(5, 10, 0, MetricDirection.LOWER_IS_BETTER), 0.5
        )
        self.assertEqual(
            frontier_score(25, 10, 20, MetricDirection.HIGHER_IS_BETTER), 1.0
        )
        self.assertEqual(
            frontier_score(5, 10, 20, MetricDirection.HIGHER_IS_BETTER), 0.0
        )

    def test_chain_hands_exact_artifact_to_next_environment(self):
        stages = (
            spec("canonicalize", output_kind="normalized"),
            spec(
                "transfer",
                input_kind="normalized",
                output_kind="witness",
                cohort="cohort-b",
            ),
            spec(
                "verify",
                input_kind="witness",
                output_kind="verified",
                cohort="cohort-c",
            ),
        )
        seen = []

        def executor(environment, payload):
            seen.append((environment.environment_id, payload))
            if environment.environment_id == "canonicalize":
                return StageExecution({"normal_form": payload["formula"]}, 0.6, 10)
            if environment.environment_id == "transfer":
                return StageExecution({"witness": [1, -2]}, 0.8, 20)
            return StageExecution({"certificate_valid": True}, 1.0, 30)

        result = run_chain("full-loop", stages, self.seed, executor)
        self.assertTrue(result.complete)
        self.assertEqual(len(result.stages), 3)
        self.assertEqual(result.total_cost_ns, 60)
        self.assertEqual(result.stages[0].output_payload_bytes, len(b'{"normal_form":"f0"}'))
        self.assertGreater(result.stages[1].output_payload_bytes, 0)
        self.assertGreater(result.stages[2].output_payload_bytes, 0)
        self.assertEqual(
            result.stages[0].output_artifact_sha256,
            result.stages[1].input_artifact_sha256,
        )
        self.assertEqual(
            result.stages[1].output_artifact_sha256,
            result.stages[2].input_artifact_sha256,
        )
        self.assertEqual(seen[1][1], {"normal_form": "f0"})
        self.assertEqual(seen[2][1], {"witness": [1, -2]})
        self.assertFalse(result.rsi_verified)

    def test_invalid_handoff_schema_is_rejected_before_execution(self):
        stages = (
            spec("first", output_kind="normalized", output_schema="v2"),
            spec("second", input_kind="normalized", input_schema="v1"),
        )
        with self.assertRaisesRegex(ValueError, "handoff schema mismatch"):
            run_chain("bad-schema", stages, self.seed, lambda *_: None)

    def test_budget_overrun_stops_chain_and_does_not_emit_artifact(self):
        stages = (
            spec("first", output_kind="normalized", budget_ns=5),
            spec("second", input_kind="normalized"),
        )
        calls = []

        def executor(environment, payload):
            calls.append(environment.environment_id)
            return StageExecution({"next": True}, 0.5, 6)

        result = run_chain("over-budget", stages, self.seed, executor)
        self.assertFalse(result.complete)
        self.assertEqual(calls, ["first"])
        self.assertEqual(result.stages[0].status, StageStatus.BUDGET_EXCEEDED)
        self.assertIsNone(result.stages[0].output_artifact_sha256)
        self.assertEqual(result.final_artifact_sha256, self.seed.artifact_sha256)

    def test_invalid_deliverable_stops_chain(self):
        stages = (
            spec("first", output_kind="normalized"),
            spec("second", input_kind="normalized"),
        )
        result = run_chain(
            "invalid",
            stages,
            self.seed,
            lambda *_: StageExecution(None, 1.0, 1, deliverable_valid=False),
        )
        self.assertEqual(result.stages[0].status, StageStatus.INVALID_DELIVERABLE)
        self.assertEqual(len(result.stages), 1)
        self.assertFalse(result.complete)

    def test_boolean_or_missing_metric_fails_closed(self):
        stage = spec("first")
        for metric in (True, None, float("nan"), float("inf")):
            result = run_chain(
                "invalid-metric",
                (stage,),
                self.seed,
                lambda *_args, metric=metric: StageExecution({"ok": True}, metric, 1),
            )
            self.assertEqual(result.stages[0].status, StageStatus.INVALID_METRIC)
            self.assertFalse(result.complete)


    def test_artifact_digest_binds_envelope_metadata_and_parent(self):
        first = EnvironmentArtifact.create(
            artifact_id="same-payload-a",
            kind="seed",
            schema_version="v1",
            producer_environment="fixture-a",
            payload={"same": "bytes"},
        )
        second = EnvironmentArtifact.create(
            artifact_id="same-payload-b",
            kind="other-kind",
            schema_version="v2",
            producer_environment="fixture-b",
            payload={"same": "bytes"},
        )
        self.assertEqual(first.payload_sha256, second.payload_sha256)
        self.assertNotEqual(first.artifact_sha256, second.artifact_sha256)
        child_a = EnvironmentArtifact.create(
            artifact_id="child",
            kind="candidate",
            schema_version="v1",
            producer_environment="stage",
            payload={"candidate": 1},
            parent_sha256=first.artifact_sha256,
        )
        child_b = EnvironmentArtifact.create(
            artifact_id="child",
            kind="candidate",
            schema_version="v1",
            producer_environment="stage",
            payload={"candidate": 1},
            parent_sha256=second.artifact_sha256,
        )
        self.assertNotEqual(child_a.artifact_sha256, child_b.artifact_sha256)

    def test_mutated_or_invalid_artifact_digest_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            EnvironmentArtifact(
                artifact_id="tampered",
                kind="seed",
                schema_version="v1",
                producer_environment="fixture",
                payload_json='{"formula":"changed"}',
                payload_sha256=self.seed.payload_sha256,
            )

    def test_fanout_reuses_same_framework_with_independent_cohorts(self):
        framework = EnvironmentArtifact.create(
            artifact_id="framework-v1",
            kind="framework",
            schema_version="v1",
            producer_environment="build",
            payload={"selector": "frozen-v1"},
        )
        environments = (
            spec(
                "sat-leaf",
                domain="sat",
                input_kind="framework",
                output_kind="sat-result",
                cohort="sat-holdout",
            ),
            spec(
                "graph-leaf",
                domain="graph",
                input_kind="framework",
                output_kind="graph-result",
                cohort="graph-holdout",
            ),
            spec(
                "agent-leaf",
                domain="agent-trace",
                input_kind="framework",
                output_kind="agent-result",
                cohort="agent-holdout",
            ),
        )
        result = run_fanout(
            "framework-transfer",
            environments,
            framework,
            lambda environment, payload: StageExecution(
                {"domain": environment.domain, "framework": payload["selector"]},
                0.5,
                10,
            ),
        )
        self.assertTrue(result.complete)
        self.assertEqual(len(result.branches), 3)
        self.assertEqual(
            {branch.stages[0].input_artifact_sha256 for branch in result.branches},
            {framework.artifact_sha256},
        )
        self.assertEqual(
            {branch.stages[0].domain for branch in result.branches},
            {"sat", "graph", "agent-trace"},
        )

    def test_fanout_rejects_shared_cohort(self):
        framework = EnvironmentArtifact.create(
            artifact_id="framework-v1",
            kind="framework",
            schema_version="v1",
            producer_environment="build",
            payload={"selector": "v1"},
        )
        environments = (
            spec("sat", input_kind="framework", cohort="same"),
            spec("graph", domain="graph", input_kind="framework", cohort="same"),
        )
        with self.assertRaisesRegex(ValueError, "cohorts must be independent"):
            run_fanout("bad-fanout", environments, framework, lambda *_: None)

    def test_fanout_fails_when_one_leaf_fails(self):
        framework = EnvironmentArtifact.create(
            artifact_id="framework-v1",
            kind="framework",
            schema_version="v1",
            producer_environment="build",
            payload={"selector": "v1"},
        )
        environments = (
            spec("sat", input_kind="framework", cohort="sat"),
            spec("graph", domain="graph", input_kind="framework", cohort="graph"),
        )

        def executor(environment, payload):
            return StageExecution(
                {"ok": True},
                0.5,
                1,
                deliverable_valid=environment.domain != "graph",
            )

        result = run_fanout("partial", environments, framework, executor)
        self.assertFalse(result.complete)
        self.assertTrue(result.branches[0].complete)
        self.assertFalse(result.branches[1].complete)

    def test_pivot_summary_counts_moves_after_results(self):
        summary = summarize_result_transitions(
            [ResearchMove.TUNE, "tune", "pivot", "debug", "pivot"]
        )
        self.assertEqual(summary["result_count"], 5)
        self.assertEqual(summary["pivot_count"], 2)
        self.assertEqual(summary["tune_count"], 2)
        self.assertEqual(summary["pivot_rate"], 0.4)
        self.assertEqual(summary["tune_to_pivot_ratio"], 1.0)

    def test_unknown_research_move_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown research move"):
            summarize_result_transitions(["repeat", "maybe"])


if __name__ == "__main__":
    unittest.main()
