import unittest

from strataloop.models import FailureEpisode, ProbeStage
from strataloop.probe import next_probe_stage


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.failure = FailureEpisode(
            failure_id="f",
            failure_class="habit",
            symptom="candidate habit",
            affected_component="policy",
            recurrence=0.6,
            risk=0.2,
            reversibility=0.9,
            evidence_count=10,
        )

    def test_probe_authority_is_gradual(self):
        self.assertEqual(
            next_probe_stage(self.failure, current=ProbeStage.OBSERVE, positive_observations=2),
            ProbeStage.SHADOW,
        )
        self.assertEqual(
            next_probe_stage(self.failure, current=ProbeStage.SHADOW, positive_observations=5),
            ProbeStage.SUGGEST,
        )


if __name__ == "__main__":
    unittest.main()
