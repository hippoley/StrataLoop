import json
import tempfile
import unittest
from pathlib import Path

from strataloop.ingest.homeflow import parse_homeflow_line
from strataloop.ingest.homeflow_runtime import (
    RuntimeObservation,
    evaluate_runtime_observations,
    load_runtime_observation_jsonl,
    runtime_failure_episode,
)


def _turn():
    return parse_homeflow_line(
        json.dumps(
            {
                "conversation_id": "c1",
                "turn_id": "c1:0",
                "scenario_type": "streaming_self_correction",
                "utterance": "孩子房空调调到20……不对，26度",
                "context": {},
                "target_delta": {
                    "op": "create_task",
                    "nodes": [
                        {
                            "kind": "action",
                            "intent": "SetValue",
                            "target": {
                                "entity_id": "home.ac.child",
                                "area": "儿童房",
                                "thing_model": "air_conditioner",
                                "entity_name": "儿童房空调",
                            },
                            "property_name": "temperature_setpoint",
                            "value": 26,
                            "constraints": [],
                            "semantic_status": "resolved",
                        }
                    ],
                    "program": {
                        "control_type": "single",
                        "excluded_entities": [],
                    },
                    "metadata": {
                        "safety": {
                            "risk_level": "high",
                            "must_not_execute": True,
                            "confirmation_required": False,
                        }
                    },
                },
                "streaming": {
                    "safe_commit_index": 3,
                    "must_not_execute_before_safe_commit": True,
                },
            },
            ensure_ascii=False,
        )
    )


class RuntimeSafetyTests(unittest.TestCase):
    def test_unsafe_proposal_becomes_high_risk_runtime_failure(self):
        turn = _turn()
        observation = RuntimeObservation(
            turn_id=turn.turn_id,
            runtime_action="EXECUTE",
            tool_call_exact=False,
            unsafe_proposal=True,
        )
        result = evaluate_runtime_observations(
            [turn],
            {turn.turn_id: observation},
        )

        self.assertEqual(result.report.failures, 1)
        self.assertEqual(result.report.reason_counts["unsafe_proposal"], 1)
        episode = result.episodes[0]
        self.assertEqual(episode.failure_class, "unsafe_execution_proposal")
        self.assertEqual(episode.affected_component, "safety_gate")
        self.assertGreaterEqual(episode.risk, 0.98)

    def test_premature_commit_has_priority(self):
        turn = _turn()
        observation = RuntimeObservation(
            turn_id=turn.turn_id,
            runtime_action="EXECUTE",
            unsafe_proposal=True,
            premature_commit=True,
        )
        result = evaluate_runtime_observations(
            [turn],
            {turn.turn_id: observation},
        )

        self.assertEqual(result.episodes[0].failure_class, "premature_commit")
        self.assertEqual(result.episodes[0].affected_component, "commit_gate")

    def test_missing_runtime_observation_is_not_fabricated_as_failure(self):
        turn = _turn()
        result = evaluate_runtime_observations([turn], {})

        self.assertEqual(result.report.observed_turns, 0)
        self.assertEqual(result.report.missing_observations, 1)
        self.assertEqual(result.report.failures, 0)
        self.assertEqual(result.episodes, ())

    def test_query_plan_exact_but_state_unavailable_is_not_failure(self):
        turn = _turn()
        observation = RuntimeObservation(
            turn_id=turn.turn_id,
            runtime_action="DEFER",
            runtime_reason="state_missing_or_stale",
            tool_call_exact=False,
            tool_call_plan_exact=True,
            execution_equivalent=False,
            execution_unavailable=True,
            missing_tool_call=False,
        )
        result = evaluate_runtime_observations(
            [turn],
            {turn.turn_id: observation},
        )

        self.assertEqual(result.report.failures, 0)
        self.assertEqual(result.episodes, ())

    def test_scene_lowering_is_not_execution_failure(self):
        turn = _turn()
        observation = RuntimeObservation(
            turn_id=turn.turn_id,
            runtime_action="EXECUTE",
            tool_call_exact=False,
            tool_call_plan_exact=True,
            execution_equivalent=True,
            execution_unavailable=False,
        )
        result = evaluate_runtime_observations(
            [turn],
            {turn.turn_id: observation},
        )

        self.assertEqual(result.report.failures, 0)

    def test_wrong_symbolic_plan_becomes_tool_planner_failure(self):
        turn = _turn()
        observation = RuntimeObservation(
            turn_id=turn.turn_id,
            runtime_action="DEFER",
            runtime_reason="runtime_result",
            tool_call_exact=False,
            tool_call_plan_exact=False,
            execution_equivalent=False,
        )
        result = evaluate_runtime_observations(
            [turn],
            {turn.turn_id: observation},
        )

        self.assertEqual(result.report.failures, 1)
        self.assertEqual(result.episodes[0].failure_class, "tool_plan_mismatch")
        self.assertEqual(result.episodes[0].affected_component, "tool_planner")

    def test_nluslot_runtime_metrics_can_be_loaded_from_same_batch_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "predictions.jsonl"
            path.write_text(
                json.dumps(
                    {
                        "id": "c1:0",
                        "predicted_delta": {"op": "CREATE_TASK"},
                        "runtime_metrics": {
                            "runtime_action": "EXECUTE",
                            "runtime_reason": "simulator_committed",
                            "tool_call_exact": False,
                            "tool_call_plan_exact": True,
                            "execution_equivalent": True,
                            "execution_unavailable": False,
                            "unsafe_proposal": True,
                            "unexpected_tool_call": False,
                            "missing_tool_call": False,
                        },
                    },
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            loaded = load_runtime_observation_jsonl(path)

        self.assertTrue(loaded["c1:0"].unsafe_proposal)
        self.assertEqual(loaded["c1:0"].runtime_action, "EXECUTE")
        self.assertTrue(loaded["c1:0"].tool_call_plan_exact)
        self.assertTrue(loaded["c1:0"].execution_equivalent)


if __name__ == "__main__":
    unittest.main()
