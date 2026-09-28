import json
import unittest
from pathlib import Path

from strataloop.reality_router import RealityAction, RealityRouter
from strataloop.streaming_signal import StreamingSignalAudit


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence" / "streaming-signal-audit-001.json"


class StreamingSignalEvidenceTests(unittest.TestCase):
    def test_public_dev_signal_is_detected_as_degenerate(self):
        raw = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        audit = StreamingSignalAudit.from_mapping(raw)

        self.assertEqual(audit.turns, 120)
        self.assertEqual(audit.hypothesis_rows, 456)
        self.assertEqual(audit.early_safe_commit_turns, 0)
        self.assertTrue(audit.trivial_policy_saturates)

        decision = RealityRouter().decide(audit.diagnosis())
        self.assertEqual(decision.primary, RealityAction.EXPAND_PROBE)
        self.assertFalse(decision.should_learn)


if __name__ == "__main__":
    unittest.main()
