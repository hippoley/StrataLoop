import unittest

from strataloop.adapters.gepa.contracts import GEPAExperimentResult
from strataloop.adapters.gepa.runner import as_arena_contender
from strataloop.models import (
    ImprovementKind,
    ImprovementProposal,
    ImprovementReceipt,
    ProbeStage,
)


class GEPAArenaInteropTests(unittest.TestCase):
    def test_completed_gepa_result_enters_arena_as_validation_evidence(self):
        proposal = ImprovementProposal(
            ImprovementKind.PROMPT,
            "GEPA prompt",
            "correction_resolution",
            0.25,
            context_tokens=72,
            latency_ms=12,
            requires_network=False,
            adaptation_cost_usd=1.2,
            adaptation_metric_calls=32,
        )
        receipt = ImprovementReceipt(
            "correction_resolution",
            proposal,
            ProbeStage.SHADOW,
            0.4,
            0.7,
            0.0,
            True,
        )
        result = GEPAExperimentResult(
            "correction_resolution",
            "optimized instruction",
            proposal,
            receipt,
            0.4,
            0.65,
            0.4,
            0.7,
            1.0,
            1.0,
            32,
            1.2,
        )

        contender = as_arena_contender(result)
        self.assertEqual(contender.provider, "dspy.GEPA")
        self.assertEqual(contender.selection_split, "validation")
        self.assertIs(contender.proposal, proposal)
        self.assertEqual(contender.artifact, "optimized instruction")


if __name__ == "__main__":
    unittest.main()
