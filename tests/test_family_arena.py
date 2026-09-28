import unittest

from strataloop.family_arena import (
    CrossFamilyShadowArena,
    ShadowFamilyResult,
)


class CrossFamilyShadowArenaTests(unittest.TestCase):
    def test_identical_cohort_is_required(self):
        arena = CrossFamilyShadowArena()
        copy = ShadowFamilyResult(
            family="schema_copy_v1",
            candidate_id="copy",
            cohort_sha256="a" * 64,
            incumbent_score=0.91,
            shadow_score=0.53,
            latency_ms=61,
            runtime_ram_mb=311,
        )
        needle = ShadowFamilyResult(
            family="needle_inspired_v1",
            candidate_id="needle",
            cohort_sha256="b" * 64,
            incumbent_score=0.91,
            shadow_score=0.60,
            latency_ms=70,
            runtime_ram_mb=320,
        )
        with self.assertRaises(ValueError):
            arena.rank((copy, needle))

    def test_family_ranking_prefers_reality_gain_before_cost(self):
        arena = CrossFamilyShadowArena()
        cohort = "c" * 64
        copy = ShadowFamilyResult(
            family="schema_copy_v1",
            candidate_id="copy",
            cohort_sha256=cohort,
            incumbent_score=0.91,
            shadow_score=0.53,
            latency_ms=61,
            runtime_ram_mb=311,
        )
        needle = ShadowFamilyResult(
            family="needle_inspired_v1",
            candidate_id="needle",
            cohort_sha256=cohort,
            incumbent_score=0.91,
            shadow_score=0.62,
            latency_ms=80,
            runtime_ram_mb=330,
        )
        ranking = arena.rank((copy, needle))
        self.assertEqual(ranking.winner.family, "needle_inspired_v1")
        self.assertGreater(
            ranking.winner.relative_gain,
            ranking.ranked[1].relative_gain,
        )

    def test_cost_breaks_quality_tie(self):
        arena = CrossFamilyShadowArena()
        cohort = "d" * 64
        lean = ShadowFamilyResult(
            family="lean",
            candidate_id="lean",
            cohort_sha256=cohort,
            incumbent_score=0.90,
            shadow_score=0.80,
            latency_ms=30,
            runtime_ram_mb=200,
        )
        heavy = ShadowFamilyResult(
            family="heavy",
            candidate_id="heavy",
            cohort_sha256=cohort,
            incumbent_score=0.90,
            shadow_score=0.80,
            latency_ms=60,
            runtime_ram_mb=400,
        )
        ranking = arena.rank((heavy, lean))
        self.assertEqual(ranking.winner.family, "lean")


if __name__ == "__main__":
    unittest.main()
