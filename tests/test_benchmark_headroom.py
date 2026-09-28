import json
import unittest
from pathlib import Path

from strataloop.benchmark_headroom import BenchmarkHeadroomAudit
from strataloop.reality_router import RealityAction, RealityRouter


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence" / "incumbent-headroom-audit-010.json"


class BenchmarkHeadroomEvidenceTests(unittest.TestCase):
    def test_real_probe_002_routes_to_expand_probe(self):
        data = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        probe = data["probe"]
        incumbent = data["incumbent"]
        gaps = data["non_learning_gaps"]

        audit = BenchmarkHeadroomAudit(
            probe_id=probe["probe_id"],
            sample_count=probe["turns"],
            home_count=probe["homes"],
            scenario_count=probe["scenarios"],
            actionable_agent_defects=incumbent[
                "actionable_agent_defects"
            ],
            benchmark_adjudication_required=gaps[
                "benchmark_adjudication_required"
            ],
            environment_or_runtime_gaps=gaps[
                "environment_or_runtime_unavailable"
            ],
            speech_evidence_sha256=probe[
                "speech_evidence_sha256"
            ],
            semantic_cohort_sha256=probe[
                "semantic_cohort_sha256"
            ],
        )

        self.assertTrue(audit.incumbent_is_actionably_saturated)
        decision = RealityRouter().decide(audit.diagnosis())
        self.assertEqual(decision.primary, RealityAction.EXPAND_PROBE)
        self.assertFalse(decision.should_learn)
        self.assertIn("no actionable failures", decision.reason)

    def test_new_actionable_defects_restore_learning_headroom(self):
        audit = BenchmarkHeadroomAudit(
            probe_id="new-reality-probe",
            sample_count=50,
            home_count=5,
            scenario_count=8,
            actionable_agent_defects=7,
            benchmark_adjudication_required=0,
            environment_or_runtime_gaps=0,
        )
        self.assertFalse(audit.incumbent_is_actionably_saturated)
        decision = RealityRouter().decide(audit.diagnosis())
        self.assertEqual(decision.primary, RealityAction.LEARN)
        self.assertTrue(decision.should_learn)


if __name__ == "__main__":
    unittest.main()
