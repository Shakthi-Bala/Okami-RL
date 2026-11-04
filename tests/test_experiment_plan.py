import unittest
from scripts.run_genichiro_plan import schedule


class ExperimentPlanTests(unittest.TestCase):
    def test_two_stages_preserve_fallback_window_and_global_deadline(self):
        now=1000;deadline=now+8*3600
        stages=schedule(now,deadline)
        self.assertLess(stages[0]['deadline'],stages[1]['deadline'])
        self.assertEqual(stages[0]['deadline'],now+3*3600)
        self.assertEqual(stages[1]['deadline'],deadline)
        self.assertEqual(stages[1]['temperature'],'20')
        self.assertGreaterEqual(deadline-stages[0]['deadline'],90*60)

    def test_expired_or_insufficient_authorization_cannot_start_plan(self):
        for deadline in (900,1000,1000+90*60):
            with self.assertRaises(ValueError):schedule(1000,deadline)


if __name__=='__main__':unittest.main()
