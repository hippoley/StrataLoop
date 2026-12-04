import unittest
from strataloop.discovery_lab import discover, experiment


class DiscoveryLabTests(unittest.TestCase):
    def test_all_hidden_worlds(self):
        result = experiment()
        for name, arms in result["worlds"].items():
            with self.subTest(world=name):
                for arm in arms.values():
                    self.assertEqual(arm["status"], "IDENTIFIED")
                    self.assertEqual(arm["survivors"], [name])
                    self.assertLessEqual(arm["spent"], arm["budget"])
                self.assertEqual(arms["information"]["spent"], 3)
                self.assertEqual(arms["fixed"]["spent"], 8)

    def test_zero_budget_and_unknown(self):
        h = {"a": {"p": True}, "b": {"p": False}}
        r = discover(h, {"p": 1}, lambda _: self.fail("unexpected call"), 0)
        self.assertEqual(r["status"], "UNRESOLVED")
        self.assertEqual(r["spent"], 0)

    def test_negative_result_is_retained(self):
        h = {"a": {"p": True}, "b": {"p": False}}
        r = discover(h, {"p": 1}, lambda _: False, 1)
        self.assertEqual(r["ledger"][0]["eliminated"], ["a"])
        self.assertEqual(r["survivors"], ["b"])

    def test_model_mismatch_on_control(self):
        h = {"a": {"p": True}, "b": {"p": True}}
        r = discover(h, {"p": 1}, lambda _: False, 1, strategy="fixed")
        self.assertEqual(r["status"], "MODEL_MISMATCH")

    def test_invalid_inputs(self):
        h = {"a": {"p": True}, "b": {"p": False}}
        for cost in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                discover(h, {"p": cost}, lambda _: True, 4)
        with self.assertRaises(ValueError):
            discover(h, {"p": 1}, lambda _: 1, 4)
        with self.assertRaises(ValueError):
            discover(h, {"p": 1}, lambda _: True, True)
