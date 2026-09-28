import unittest

from strataloop.arena import ArenaContender, FamilyArena
from strataloop.authority import (
    AuthorityIssuer,
    AuthorityStage,
)
from strataloop.evidence import (
    PromotionAssessment,
    PromotionDecision,
)
from strataloop.models import (
    ImprovementKind,
    ImprovementProposal,
    ResourceBudget,
)


class AuthorityGrantTests(unittest.TestCase):
    def setUp(self):
        self.issuer = AuthorityIssuer()
        self.budget = ResourceBudget(
            max_latency_ms=100,
            max_ram_mb=512,
            max_adaptation_cost_usd=10,
        )

    def contender(self, gain=0.2, kind=ImprovementKind.WEIGHTS):
        return ArenaContender(
            contender_id="weights:candidate",
            provider="nluslot.schema_copy_v1",
            proposal=ImprovementProposal(
                kind=kind,
                hypothesis="shadow candidate beats incumbent",
                target_component="semantic_policy",
                expected_quality_gain=gain,
                latency_ms=20,
                runtime_ram_mb=64,
                adaptation_cost_usd=1,
            ),
            selection_split="validation",
        )

    def accepted_promotion(self):
        return PromotionAssessment(
            PromotionDecision.ACCEPT,
            {"quality": 0.1},
            (),
        )

    def test_zero_gain_candidate_cannot_receive_canary_authority(self):
        arena = FamilyArena().decide(
            (self.contender(gain=0.0),),
            self.budget,
        )
        decision = self.issuer.issue_canary(
            arena=arena,
            promotion=self.accepted_promotion(),
            model_sha256="a" * 64,
            evidence_digest="receipt-sha",
        )
        self.assertFalse(decision.granted)
        self.assertIsNone(decision.grant)
        self.assertIn("incumbent", decision.reason)

    def test_accepted_weights_winner_gets_bounded_canary_only(self):
        arena = FamilyArena().decide(
            (self.contender(),),
            self.budget,
        )
        decision = self.issuer.issue_canary(
            arena=arena,
            promotion=self.accepted_promotion(),
            model_sha256="a" * 64,
            evidence_digest="heldout-receipt-sha",
            traffic_fraction=0.05,
            allowed_slices=("correction", "relative_action"),
            rollback_guards={
                "unsafe_proposal_rate": 0.0,
                "unexpected_tool_call_rate": 0.01,
            },
        )
        self.assertTrue(decision.granted)
        self.assertEqual(decision.grant.stage, AuthorityStage.CANARY)
        self.assertEqual(decision.grant.max_traffic_fraction, 0.05)
        self.assertFalse(decision.grant.production_verified)

    def test_rejected_heldout_promotion_never_grants_authority(self):
        arena = FamilyArena().decide(
            (self.contender(),),
            self.budget,
        )
        rejected = PromotionAssessment(
            PromotionDecision.REJECT,
            {"quality": 0.1},
            ("regression guard failed",),
        )
        decision = self.issuer.issue_canary(
            arena=arena,
            promotion=rejected,
            model_sha256="a" * 64,
            evidence_digest="rejected-receipt",
        )
        self.assertFalse(decision.granted)

    def test_prompt_or_skill_winner_does_not_receive_model_authority_grant(self):
        arena = FamilyArena().decide(
            (self.contender(kind=ImprovementKind.SKILL),),
            self.budget,
        )
        decision = self.issuer.issue_canary(
            arena=arena,
            promotion=self.accepted_promotion(),
            model_sha256="a" * 64,
            evidence_digest="receipt",
        )
        self.assertFalse(decision.granted)
        self.assertIn("weight", decision.reason)

    def test_canary_requires_explicit_production_verification_before_active(self):
        arena = FamilyArena().decide(
            (self.contender(),),
            self.budget,
        )
        canary = self.issuer.issue_canary(
            arena=arena,
            promotion=self.accepted_promotion(),
            model_sha256="a" * 64,
            evidence_digest="heldout",
        ).grant

        blocked = self.issuer.activate(
            canary,
            production_verified=False,
            production_evidence_digest="prod",
        )
        self.assertFalse(blocked.granted)

        active = self.issuer.activate(
            canary,
            production_verified=True,
            production_evidence_digest="prod-receipt",
        )
        self.assertTrue(active.granted)
        self.assertEqual(active.grant.stage, AuthorityStage.ACTIVE)
        self.assertEqual(active.grant.max_traffic_fraction, 1.0)

    def test_revoke_forces_zero_traffic(self):
        arena = FamilyArena().decide(
            (self.contender(),),
            self.budget,
        )
        canary = self.issuer.issue_canary(
            arena=arena,
            promotion=self.accepted_promotion(),
            model_sha256="a" * 64,
            evidence_digest="heldout",
        ).grant
        revoked = self.issuer.revoke(
            canary,
            reason="unsafe proposal observed",
            evidence_digest="rollback-receipt",
        )
        self.assertEqual(revoked.stage, AuthorityStage.REVOKED)
        self.assertEqual(revoked.max_traffic_fraction, 0.0)
        self.assertEqual(revoked.evidence_digest, "rollback-receipt")


if __name__ == "__main__":
    unittest.main()
