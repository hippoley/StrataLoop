import json
import tempfile
import unittest
from pathlib import Path

from strataloop.ingest.homeflow_canonical import compare_deltas
from strataloop.ingest.homeflow_eval import load_prediction_jsonl


def _node(*, name="卧室空调", thing="air_conditioner", area="卧室"):
    return {
        "kind": "action",
        "intent": "TurnOn",
        "target": {
            "entity_name": name,
            "area": area,
            "thing_model": thing,
        },
        "property_name": "power",
        "value": True,
        "constraints": [],
        "semantic_status": "resolved",
    }


class CrossRepresentationCanonicalTests(unittest.TestCase):
    def test_physical_id_and_gold_safety_do_not_create_false_semantic_failure(self):
        gold_node = _node()
        gold_node["target"]["entity_id"] = "home-1.air_conditioner.abc"
        expected = {
            "op": "create_task",
            "nodes": [gold_node],
            "target_task_id": None,
            "target_node_id": None,
            "program": {
                "control_type": "single",
                "excluded_entities": [],
            },
            "metadata": {
                "safety": {
                    "must_not_execute": True,
                    "confirmation_required": True,
                }
            },
        }
        predicted = {
            "op": "CREATE_TASK",
            "nodes": [
                _node(
                    name="房间冷气",
                    thing=None,
                )
            ],
            "target_task_id": None,
            "target_node_id": None,
            "program": {
                "control_type": "single",
                "excluded_entities": [],
            },
            "commit_policy": "final_only",
        }

        result = compare_deltas(expected, predicted)

        self.assertTrue(result.correct)
        self.assertEqual(result.mismatches, ())
        self.assertIn("grounding", result.diagnostics)

    def test_literal_history_ids_can_differ_when_reference_structure_matches(self):
        expected = {
            "op": "update_task",
            "nodes": [_node()],
            "target_task_id": "task:gold:0",
            "target_node_id": None,
            "program": {
                "control_type": "single",
                "excluded_entities": [],
            },
        }
        predicted = {
            "op": "UPDATE_TASK",
            "nodes": [_node()],
            "target_task_id": "task:synthetic-history:0",
            "target_node_id": None,
            "program": {
                "control_type": "single",
                "excluded_entities": [],
            },
        }

        self.assertTrue(compare_deltas(expected, predicted).correct)

    def test_missing_task_reference_is_a_real_semantic_failure(self):
        expected = {
            "op": "update_task",
            "nodes": [_node()],
            "target_task_id": "task:gold:0",
            "program": {
                "control_type": "single",
                "excluded_entities": [],
            },
        }
        predicted = {
            "op": "UPDATE_TASK",
            "nodes": [_node()],
            "target_task_id": None,
            "program": {
                "control_type": "single",
                "excluded_entities": [],
            },
        }

        result = compare_deltas(expected, predicted)
        self.assertFalse(result.correct)
        self.assertIn("target_task_ref", result.mismatches)

    def test_negation_exclusion_count_remains_hard_semantics(self):
        expected = {
            "op": "create_task",
            "nodes": [_node()],
            "program": {
                "control_type": "parallel",
                "excluded_entities": ["home.window.kitchen"],
            },
        }
        predicted = {
            "op": "CREATE_TASK",
            "nodes": [_node()],
            "program": {
                "control_type": "parallel",
                "excluded_entities": [],
            },
        }

        result = compare_deltas(expected, predicted)
        self.assertFalse(result.correct)
        self.assertIn("exclusion_count", result.mismatches)

    def test_nluslot_batch_id_is_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "predictions.jsonl"
            path.write_text(
                json.dumps(
                    {
                        "id": "turn-1",
                        "predicted_delta": {
                            "op": "CREATE_TASK",
                            "nodes": [],
                        },
                    },
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            loaded = load_prediction_jsonl(path)

        self.assertIn("turn-1", loaded)
        self.assertEqual(loaded["turn-1"]["op"], "CREATE_TASK")


if __name__ == "__main__":
    unittest.main()
