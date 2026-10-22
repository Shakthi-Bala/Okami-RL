import unittest
from sekirogym.policy_selection import summary,decision


class SelectionTests(unittest.TestCase):
    def test_bad_lock_or_single_attempt_is_not_a_valid_comparison(self):
        row=dict(controller='a',lock_fraction=1.,lives_taken=0,peak_hp_damage=.1,peak_posture_pressure=.2)
        self.assertIsNone(summary([row],'a'))
        self.assertIsNone(summary([row,dict(row,lock_fraction=.5)],'a'))
        self.assertAlmostEqual(summary([row,row],'a')['pressure'],.2)

    def test_small_noise_retains_policy_and_clear_regression_rolls_back(self):
        base=dict(life_rate=0,pressure=.2)
        self.assertEqual(decision(base,dict(base,pressure=.21)),'retain')
        self.assertEqual(decision(base,dict(base,pressure=.1)),'rollback')
        self.assertEqual(decision(base,dict(base,pressure=.3)),'promote')
        self.assertEqual(decision(base,None),'inconclusive')

    def test_life_milestone_takes_priority_over_partial_damage(self):
        self.assertEqual(decision(dict(life_rate=0,pressure=.8),dict(life_rate=.5,pressure=.1)),'promote')
