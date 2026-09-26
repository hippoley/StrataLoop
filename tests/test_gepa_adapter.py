import importlib.util
import unittest

from strataloop.adapters.gepa.contracts import (
    GEPAUnavailableError,
    score_state_prediction,
    serialize_state,
    target_from_case,
)
from strataloop.adapters.gepa.dspy_bridge import build_examples, build_feedback_metric
from strataloop.benchmark import build_benchmark


class PureTests(unittest.TestCase):
    def test_preserve_target(self):
        case = next(c for c in build_benchmark() if c.family == "state_preservation")
        target = target_from_case(case)
        self.assertEqual(target.target_room, "bedroom")
        self.assertTrue(target.preserve_untouched)
        self.assertEqual(target.target_temp, 23)

    def test_replace_is_not_preserve(self):
        case = next(c for c in build_benchmark() if c.family == "normal_replace")
        self.assertFalse(target_from_case(case).preserve_untouched)

    def test_feedback_fields(self):
        case = next(c for c in build_benchmark() if c.family == "state_preservation")
        score, feedback = score_state_prediction(
            case,
            target_room="living room",
            preserve_untouched=False,
            target_temp=25,
        )
        self.assertEqual(score, 0.0)
        self.assertIn("target_room", feedback)
        self.assertIn("preserve_untouched", feedback)
        self.assertIn("target_temp", feedback)

    def test_stable_serialization(self):
        state = build_benchmark()[0].initial
        self.assertEqual(serialize_state(state), serialize_state(state))

    def test_missing_dspy_error(self):
        if importlib.util.find_spec("dspy") is not None:
            self.skipTest("DSPy installed")
        with self.assertRaises(GEPAUnavailableError):
            build_examples(build_benchmark()[:1])


@unittest.skipUnless(
    importlib.util.find_spec("dspy") is not None,
    "requires strataloop[gepa]",
)
class DSPyContractTests(unittest.TestCase):
    def test_real_example_and_prediction_contract(self):
        import dspy

        case = next(c for c in build_benchmark() if c.family == "correction_resolution")
        example = build_examples([case], dspy)[0]
        target = target_from_case(case)
        result = build_feedback_metric(dspy)(
            example,
            dspy.Prediction(
                target_room=target.target_room,
                preserve_untouched=target.preserve_untouched,
                target_temp=target.target_temp,
            ),
        )
        self.assertEqual(float(result.score), 1.0)
        self.assertIsNone(result.feedback)


if __name__ == "__main__":
    unittest.main()
