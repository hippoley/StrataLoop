import unittest

from strataloop.habit import TemporalHabit


class TemporalHabitTests(unittest.TestCase):
    def test_confidence_decays_without_new_evidence(self):
        habit = TemporalHabit(
            habit_id="h1",
            condition="evening",
            action="open window",
            supporting_observations=12,
            accepted_probes=5,
        )
        self.assertGreater(habit.confidence(0), habit.confidence(60))


if __name__ == "__main__":
    unittest.main()
