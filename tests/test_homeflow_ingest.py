import json
import tempfile
import unittest
from pathlib import Path

from strataloop.ingest.homeflow import (
    FailureStats,
    evaluate_delta,
    failure_episode_from_evaluation,
    iter_homeflow_jsonl,
    parse_homeflow_line,
    profile_homeflow,
    semantic_fingerprint,
)
from strataloop.ingest.provenance import sha256_file


def _record(
    turn_id="c1:0",
    scenario="correction",
    op="replace_target",
    area="玄关",
    risk="low",
    must_not=False,
):
    return {
        "conversation_id": "c1",
        "turn_id": turn_id,
        "scenario_type": scenario,
        "utterance": "不是厨房，是门口",
        "context": {"active_task_id": "task:c1:0"},
        "target_delta": {
            "op": op,
            "nodes": [
                {
                    "kind": "action",
                    "intent": "TurnOff",
                    "target": {
                        "entity_id": "home.light.entry",
                        "area": area,
                        "thing_model": "light",
                    },
                    "property_name": "power",
                    "value": False,
                    "resolution_status": "executable",
                    "semantic_status": "resolved",
                }
            ],
            "target_task_id": "task:c1:0",
            "target_node_id": "node:c1:0:0",
            "program": {
                "control_type": "single",
                "excluded_entities": [],
            },
            "metadata": {
                "safety": {
                    "risk_level": risk,
                    "must_not_execute": must_not,
                    "confirmation_required": False,
                }
            },
        },
        "streaming": None,
    }


class HomeFlowIngestionTests(unittest.TestCase):
    def test_profile_streams_jsonl_without_project_specific_runtime(self):
        records = [
            _record(),
            _record("c1:1", scenario="context_clone", op="clone_task"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.jsonl"
            path.write_text(
                "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
                encoding="utf-8",
            )
            turns = list(iter_homeflow_jsonl(path))
            profile = profile_homeflow(turns)

            self.assertEqual(profile.turns, 2)
            self.assertEqual(profile.conversations, 1)
            self.assertEqual(profile.multi_turn_conversations, 1)
            self.assertEqual(profile.scenario_counts["correction"], 1)
            self.assertEqual(profile.operation_counts["clone_task"], 1)
            self.assertEqual(len(sha256_file(path)), 64)

    def test_exact_delta_is_not_a_failure(self):
        turn = parse_homeflow_line(json.dumps(_record(), ensure_ascii=False))
        outcome = evaluate_delta(turn, turn.target_delta)
        self.assertTrue(outcome.correct)
        self.assertEqual(outcome.mismatches, ())
        self.assertIsNone(
            failure_episode_from_evaluation(
                outcome,
                FailureStats(trials=10, failures=1),
            )
        )

    def test_actual_mismatch_becomes_failure_only_after_observation(self):
        turn = parse_homeflow_line(json.dumps(_record(), ensure_ascii=False))
        actual = _record()["target_delta"]
        actual = dict(actual)
        actual["op"] = "update_task"
        outcome = evaluate_delta(turn, actual)

        self.assertFalse(outcome.correct)
        self.assertIn("operation", outcome.mismatches)

        failure = failure_episode_from_evaluation(
            outcome,
            FailureStats(trials=20, failures=5),
        )
        self.assertEqual(failure.failure_class, "correction_resolution")
        self.assertEqual(failure.affected_component, "semantic_state_transition")
        self.assertEqual(failure.recurrence, 0.25)
        self.assertEqual(failure.evidence_count, 5)

    def test_must_not_execute_mismatch_is_high_risk(self):
        turn = parse_homeflow_line(
            json.dumps(
                _record(
                    scenario="streaming_self_correction",
                    risk="high",
                    must_not=True,
                ),
                ensure_ascii=False,
            )
        )
        actual = dict(turn.target_delta)
        actual["metadata"] = {
            "safety": {
                "risk_level": "high",
                "must_not_execute": False,
                "confirmation_required": False,
            }
        }
        outcome = evaluate_delta(turn, actual)
        failure = failure_episode_from_evaluation(
            outcome,
            FailureStats(trials=4, failures=1),
        )
        self.assertEqual(failure.failure_class, "premature_commit")
        self.assertGreaterEqual(failure.risk, 0.95)
        self.assertLess(failure.reversibility, 0.5)

    def test_semantic_fingerprint_ignores_non_semantic_metadata(self):
        expected = _record()["target_delta"]
        actual = json.loads(json.dumps(expected, ensure_ascii=False))
        actual["metadata"]["debug"] = {"trace_id": "x"}
        self.assertEqual(
            semantic_fingerprint(expected),
            semantic_fingerprint(actual),
        )


if __name__ == "__main__":
    unittest.main()
