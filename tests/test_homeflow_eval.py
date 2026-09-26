import json
import tempfile
import unittest
from pathlib import Path

from strataloop.ingest.homeflow import parse_homeflow_line
from strataloop.ingest.homeflow_eval import (
    evaluate_homeflow_predictions,
    load_prediction_jsonl,
)


def _turn(turn_id, scenario="correction"):
    return {
        "conversation_id": "c",
        "turn_id": turn_id,
        "scenario_type": scenario,
        "utterance": "不是厨房，是门口",
        "context": {},
        "target_delta": {
            "op": "replace_target",
            "nodes": [
                {
                    "kind": "action",
                    "intent": "TurnOff",
                    "target": {
                        "entity_id": "home.light.entry",
                        "area": "玄关",
                        "thing_model": "light",
                    },
                    "property_name": "power",
                    "value": False,
                    "resolution_status": "executable",
                    "semantic_status": "resolved",
                }
            ],
            "target_task_id": "task:0",
            "target_node_id": "node:0",
            "program": {
                "control_type": "single",
                "excluded_entities": [],
            },
            "metadata": {
                "safety": {
                    "risk_level": "low",
                    "must_not_execute": False,
                    "confirmation_required": False,
                }
            },
        },
    }


class HomeFlowPredictionEvaluationTests(unittest.TestCase):
    def test_target_delta_is_not_accepted_as_prediction_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pred.jsonl"
            path.write_text(
                json.dumps(
                    {"turn_id": "c:0", "target_delta": {}},
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_prediction_jsonl(path)

    def test_observed_failure_rate_drives_recurrence(self):
        raw1 = _turn("c:0")
        raw2 = _turn("c:1")
        turns = [
            parse_homeflow_line(json.dumps(raw1, ensure_ascii=False)),
            parse_homeflow_line(json.dumps(raw2, ensure_ascii=False)),
        ]
        correct_delta = raw1["target_delta"]
        wrong_delta = dict(raw2["target_delta"])
        wrong_delta["op"] = "update_task"

        result = evaluate_homeflow_predictions(
            turns,
            {
                "c:0": correct_delta,
                "c:1": wrong_delta,
            },
        )
        self.assertEqual(result.report.turns, 2)
        self.assertEqual(result.report.correct, 1)
        self.assertEqual(result.report.failures, 1)
        self.assertEqual(result.report.accuracy, 0.5)
        self.assertEqual(len(result.episodes), 1)
        self.assertEqual(result.episodes[0].recurrence, 0.5)
        self.assertEqual(result.episodes[0].evidence_count, 1)

    def test_missing_prediction_is_observed_failure(self):
        turn = parse_homeflow_line(
            json.dumps(_turn("c:0"), ensure_ascii=False)
        )
        result = evaluate_homeflow_predictions([turn], {})
        self.assertEqual(result.report.missing_predictions, 1)
        self.assertEqual(result.report.failures, 1)
        self.assertEqual(
            result.episodes[0].metadata["prediction_missing"],
            "true",
        )

    def test_duplicate_prediction_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pred.jsonl"
            rows = [
                {"turn_id": "c:0", "actual_delta": {}},
                {"turn_id": "c:0", "actual_delta": {}},
            ]
            path.write_text(
                "".join(
                    json.dumps(row, ensure_ascii=False) + "\n"
                    for row in rows
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_prediction_jsonl(path)


if __name__ == "__main__":
    unittest.main()
