import unittest

from sekirogym.envs.tutorial_env import opposite_pair


class OppositePairTests(unittest.TestCase):
    def test_swallowed_first_push_passes_on_later_pair(self):
        # Dec 17: first push moved ~0, second moved normally; a third push restores a valid pair.
        moves=[(0.0014,0.0061),(-0.0478,-0.3073),(0.05,0.29)]
        self.assertIsNotNone(opposite_pair(moves))

    def test_clean_first_pair_passes(self):
        self.assertIsNotNone(opposite_pair([(0.3,0.0),(-0.3,0.0),(0.0,0.0)]))

    def test_no_movement_fails(self):
        self.assertIsNone(opposite_pair([(0.0,0.0),(0.01,0.0),(0.0,0.0)]))

    def test_same_direction_fails(self):
        self.assertIsNone(opposite_pair([(0.3,0.0),(0.3,0.0),(0.3,0.0)]))

    def test_non_consecutive_pair_does_not_count(self):
        self.assertIsNone(opposite_pair([(0.3,0.0),(0.0,0.0),(-0.3,0.0)]))


if __name__=='__main__':
    unittest.main()
