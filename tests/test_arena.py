import unittest

from strataloop.arena import ArenaContender, ArenaDecisionKind, FamilyArena
from strataloop.models import (
    AdaptationBudget,
    ImprovementKind,
    ImprovementProposal,
    ImprovementReceipt,
    LearningBudget,
    ProbeStage,
    RuntimeBudget,
)


class SplitBudgetTests(unittest.TestCase):
    def test_adaptation_cost_is_not_runtime_cost(self):
        proposal = ImprovementProposal(
            ImprovementKind.PROMPT,
            "expensive to discover, cheap to run",
            "policy",
            0.20,
            context_tokens=64,
            latency_ms=8,
            adaptation_cost_usd=10,
        )
        allowed = LearningBudget(
            runtime=RuntimeBudget(
                max_context_tokens=128,
                max_latency_ms=20,
            ),
            adaptation=AdaptationBudget(max_cost_usd=15),
        )
        blocked = LearningBudget(
            runtime=RuntimeBudget(
                max_context_tokens=128,
                max_latency_ms=20,
            ),
            adaptation=AdaptationBudget(max_cost_usd=5),
        )
        self.assertTrue(proposal.runtime_feasible(allowed))
        self.assertTrue(proposal.adaptation_feasible(allowed))
        self.assertTrue(proposal.feasible(allowed))
        self.assertTrue(proposal.runtime_feasible(blocked))
        self.assertFalse(proposal.adaptation_feasible(blocked))
        self.assertFalse(proposal.feasible(blocked))

    def test_offline_runtime_blocks_network_dependency(self):
        proposal = ImprovementProposal(
            ImprovementKind.PROMPT,
            "cloud-only runtime",
            "policy",
            0.8,
            requires_network=True,
        )
        budget = LearningBudget(
            runtime=RuntimeBudget(offline_first=True),
            adaptation=AdaptationBudget(max_cost_usd=100),
        )
        self.assertFalse(proposal.feasible(budget))

    def test_metric_call_budget_is_adaptation_only(self):
        proposal = ImprovementProposal(
            ImprovementKind.PROMPT,
            "search-heavy prompt",
            "policy",
            0.4,
            adaptation_cost_usd=0.1,
            adaptation_metric_calls=80,
        )
        budget = LearningBudget(
            adaptation=AdaptationBudget(
                max_cost_usd=1,
                max_metric_calls=48,
            )
        )
        self.assertFalse(proposal.adaptation_feasible(budget))


class ArenaTests(unittest.TestCase):
    def setUp(self):
        self.budget = LearningBudget(
            runtime=RuntimeBudget(
                max_context_tokens=256,
                max_latency_ms=50,
                offline_first=True,
            ),
            adaptation=AdaptationBudget(
                max_cost_usd=20,
                max_metric_calls=100,
            ),
        )

    def test_arena_rejects_heldout_as_selection_evidence(self):
        proposal = ImprovementProposal(
            ImprovementKind.PROMPT,
            "leaky candidate",
            "correction",
            1.0,
        )
        with self.assertRaises(ValueError):
            ArenaContender(
                "leak",
                "provider-x",
                proposal,
                "heldout",
            )

    def test_arena_can_choose_external_prompt_over_local_skill(self):
        gepa = ArenaContender(
            "gepa-v1",
            "dspy.GEPA",
            ImprovementProposal(
                ImprovementKind.PROMPT,
                "reflected prompt",
                "correction",
                0.50,
                context_tokens=80,
                latency_ms=10,
                adaptation_cost_usd=8,
                adaptation_metric_calls=40,
            ),
            "validation",
            artifact="optimized prompt",
        )
        skill = ArenaContender(
            "skill-v1",
            "local.skill",
            ImprovementProposal(
                ImprovementKind.SKILL,
                "compact skill",
                "correction",
                0.22,
                context_tokens=40,
                latency_ms=3,
                adaptation_cost_usd=0.2,
                adaptation_metric_calls=5,  # synthetic measured fixture
            ),
            "validation",
            artifact="skill artifact",
        )

        selection = FamilyArena().select((gepa, skill), self.budget)
        self.assertEqual(selection.winner.contender_id, "gepa-v1")
        self.assertEqual(len(selection.ranked), 2)

    def test_arena_blocks_stronger_but_infeasible_external_candidate(self):
        cloud = ArenaContender(
            "cloud",
            "external",
            ImprovementProposal(
                ImprovementKind.PROMPT,
                "strong but cloud-only",
                "state",
                0.9,
                requires_network=True,
                adaptation_cost_usd=2,
            ),
            "validation",
        )
        local = ArenaContender(
            "local",
            "skill",
            ImprovementProposal(
                ImprovementKind.SKILL,
                "local",
                "state",
                0.2,
                context_tokens=30,
                latency_ms=2,
                adaptation_cost_usd=0.1,
                adaptation_metric_calls=5,  # synthetic measured fixture
            ),
            "validation",
        )
        selection = FamilyArena().select((cloud, local), self.budget)
        self.assertEqual(selection.winner.contender_id, "local")
        self.assertEqual(
            tuple(c.contender_id for c in selection.rejected_infeasible),
            ("cloud",),
        )


    def test_decide_keeps_incumbent_when_best_candidate_regresses(self):
        worse = ArenaContender(
            "weights-bad",
            "nluslot.schema_copy_v1",
            ImprovementProposal(
                ImprovementKind.WEIGHTS,
                "tiny student regresses validation",
                "semantic_policy",
                -0.03,
                latency_ms=10,
                runtime_ram_mb=20,
            ),
            "validation",
        )
        decision = FamilyArena().decide((worse,), self.budget)
        self.assertEqual(
            decision.kind,
            ArenaDecisionKind.KEEP_INCUMBENT,
        )
        self.assertIsNone(decision.selection)
        self.assertFalse(decision.changed)

    def test_decide_keeps_incumbent_when_positive_gain_has_negative_net_utility(self):
        costly = ArenaContender(
            "weights-costly",
            "external.weights",
            ImprovementProposal(
                ImprovementKind.WEIGHTS,
                "tiny quality gain at extreme runtime cost",
                "semantic_policy",
                0.01,
                latency_ms=49,
                runtime_ram_mb=0,
                adaptation_cost_usd=19.5,
                regression_risk=0.9,
            ),
            "validation",
        )
        decision = FamilyArena().decide((costly,), self.budget)
        self.assertEqual(
            decision.kind,
            ArenaDecisionKind.KEEP_INCUMBENT,
        )

    def test_decide_selects_candidate_only_when_it_beats_status_quo(self):
        better = ArenaContender(
            "skill-good",
            "local.skill",
            ImprovementProposal(
                ImprovementKind.SKILL,
                "measured improvement",
                "semantic_policy",
                0.20,
                latency_ms=2,
                adaptation_cost_usd=0.1,
                adaptation_metric_calls=5,  # synthetic measured fixture
            ),
            "validation",
        )
        decision = FamilyArena().decide((better,), self.budget)
        self.assertEqual(
            decision.kind,
            ArenaDecisionKind.SELECT_CANDIDATE,
        )
        self.assertTrue(decision.changed)
        self.assertEqual(
            decision.selection.winner.contender_id,
            "skill-good",
        )

    def test_missing_metric_calls_keeps_incumbent(self):
        unknown = ArenaContender(
            "unknown", "local.skill",
            ImprovementProposal(ImprovementKind.SKILL, "missing cost", "state", 0.9),
            "validation",
        )
        self.assertEqual(FamilyArena().decide((unknown,), self.budget).kind,
                         ArenaDecisionKind.KEEP_INCUMBENT)

    def test_finalize_requires_receipt_for_frozen_winner(self):
        winner = ArenaContender(
            "skill",
            "local.skill",
            ImprovementProposal(
                ImprovementKind.SKILL,
                "skill",
                "state",
                0.2,
                adaptation_metric_calls=5,  # synthetic measured fixture
            ),
            "validation",
        )
        other = ImprovementProposal(
            ImprovementKind.CODE,
            "other",
            "state",
            0.9,
        )
        selection = FamilyArena().select((winner,), self.budget)
        wrong_receipt = ImprovementReceipt(
            "state",
            other,
            ProbeStage.SHADOW,
            0.2,
            0.8,
            0.0,
            True,
        )
        with self.assertRaises(ValueError):
            FamilyArena().finalize(selection, wrong_receipt)


if __name__ == "__main__":
    unittest.main()
