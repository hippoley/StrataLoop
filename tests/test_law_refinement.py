import unittest
from strataloop.law_refinement import classify, refine, experiment
from strataloop.sat_probe import digest


def row(regime, n, period, beneficial):
    return dict(regime=regime, n=n, period=period, beneficial=beneficial)


class LawRefinementTests(unittest.TestCase):
    def test_counterexample_selects_regime_not_size(self):
        old = {"kind": "constant", "value": False}
        training = [row("invert", n, p, False) for n in (6, 7) for p in (1, 2)]
        revision = [row("one_bit", n, p, True) for n in (6, 7) for p in (1, 2)]
        result = refine(old, training, revision)
        self.assertEqual(result["status"], "CANDIDATE")
        rule = result["rule"]
        self.assertEqual(rule["feature"], "regime")
        self.assertTrue(all(classify(rule, r) == r["beneficial"]
                            for r in training + revision))
        self.assertIsNone(classify(rule, row("unknown", 6, 1, True)))

    def test_confounding_abstains(self):
        old = {"kind": "constant", "value": False}
        training = [row("invert", 6, p, False) for p in (1, 2)]
        revision = [row("one_bit", 7, p, True) for p in (1, 2)]
        r = refine(old, training, revision)
        self.assertEqual(r["status"], "AMBIGUOUS_FEATURE")
        self.assertEqual(r["rule"], old)

    def test_no_counterexample_keeps_original(self):
        old = {"kind": "constant", "value": False}
        r = refine(old, [row("invert", 6, 1, False)], [])
        self.assertEqual(r["status"], "NO_COUNTEREXAMPLE")
        self.assertEqual(r["rule"], old)

    def test_frozen_factorial_audit(self):
        r = experiment()
        self.assertEqual([len(r[k]) for k in ("training", "revision", "audit")],
                         [16, 16, 32])
        hashes = [{x["evidence"]["cohort_sha256"] for x in r[k]}
                  for k in ("training", "revision", "audit")]
        for i in range(3):
            for j in range(i):
                self.assertFalse(hashes[i] & hashes[j])
        self.assertEqual(r["frozen_sha256"], digest(r["refinement"]["rule"]))
        self.assertEqual(r["refined_errors"], len(r["counterexamples"]))
        self.assertFalse(r["rsi_verified"])
        if r["status"] == "IMPROVED_IN_SCOPE":
            self.assertLess(r["refined_errors"], r["baseline_errors"])
