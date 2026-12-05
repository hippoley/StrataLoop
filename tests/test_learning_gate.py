import unittest
from strataloop.learning_gate import train_gate, choose, assess


class LearningGateTests(unittest.TestCase):
    def test_gate_requires_repeated_positive_net_evidence(self):
        def runner(mode,cal,batches):
            return {"total_ns": 80 if mode=="one_shot" else 100,"completed":8}
        e={"n":60,"horizon":8,"calibration":[],"batches":[[0]*8]}
        self.assertFalse(train_gate([e],runner)["decisions"]["60:8"])
        p=train_gate([e,e],runner)["decisions"]
        self.assertEqual(choose("learned",e,p),"one_shot")
        self.assertEqual(choose("learned",{**e,"n":120},p),"direct")
        self.assertEqual(assess("learned",[e],p,runner)["completed"],8)

    def test_incomplete_learning_cannot_win(self):
        def runner(mode,cal,batches):
            return {"total_ns": 1 if mode=="one_shot" else 100,
                    "completed": 7 if mode=="one_shot" else 8}
        e={"n":60,"horizon":8,"calibration":[],"batches":[[0]*8]}
        self.assertFalse(train_gate([e,e],runner)["decisions"]["60:8"])
