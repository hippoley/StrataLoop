import unittest

from strataloop.benchmark import build_benchmark
from strataloop.models import ImprovementKind
from strataloop.tournament import run_tournament


class TournamentTests(unittest.TestCase):
    def test_benchmark_has_200_cases(self):
        cases = build_benchmark()
        self.assertEqual(len(cases), 200)
        self.assertEqual(sum(case.split == "adapt" for case in cases), 100)
        self.assertEqual(sum(case.split == "heldout" for case in cases), 100)

    def test_router_uses_multiple_learning_mechanisms(self):
        result = run_tournament()["strataloop"]
        self.assertEqual(result.selected["correction_resolution"], ImprovementKind.PROMPT)
        self.assertEqual(result.selected["state_preservation"], ImprovementKind.SKILL)
        self.assertEqual(result.selected["safety_guard"], ImprovementKind.CODE)

    def test_strataloop_beats_single_mechanism_strategies(self):
        results = run_tournament()
        winner = results["strataloop"].heldout_accuracy
        self.assertGreater(winner, results["always_prompt"].heldout_accuracy)
        self.assertGreater(winner, results["always_skill"].heldout_accuracy)
        self.assertGreater(winner, results["always_code"].heldout_accuracy)

    def test_strataloop_receipts_are_accepted(self):
        receipts = run_tournament()["strataloop"].receipts
        self.assertEqual(len(receipts), 3)
        self.assertTrue(all(receipt.accepted for receipt in receipts))


if __name__ == "__main__":
    unittest.main()
