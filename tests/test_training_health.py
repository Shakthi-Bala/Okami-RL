import unittest
import json
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from sekirogym.training_health import optimization_record, practice_milestone


class TrainingHealthTests(unittest.TestCase):
    def test_optimization_ignores_missing_and_nonfinite_metrics(self):
        record = optimization_record({'train/approx_kl': .02, 'train/value_loss': float('nan'),
                                      'train/explained_variance': float('-inf'), 'other': 1}, 512)
        self.assertEqual(record, {'timesteps': 512, 'approx_kl': .02})

    def test_only_new_explicit_practice_lives_are_milestones(self):
        info = dict(practice_only=True, result='loss', lives_taken=1, episode=10)
        self.assertEqual(practice_milestone(info, 0, 2)['lives_taken'], 1)
        self.assertIsNone(practice_milestone(info, 1, 2))
        for changes in ({'practice_only': False}, {'lives_taken': 0}, {'lives_taken': 3},
                        {'lives_taken': True}):
            self.assertIsNone(practice_milestone(dict(info, **changes), 0, 2))
        self.assertIsNone(practice_milestone({'practice_only': True, 'lives_taken': 2}, 0, 2))

    def test_milestone_policy_is_saved_after_pause_before_the_update(self):
        from scripts.train_ppo import Hooks
        events = []
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            env = SimpleNamespace(target_name='genichiro_tutorial', lives=2,
                                  pause=lambda: events.append('paused'))
            hooks = Hooks(env, SimpleNamespace(), folder, time.time() + 60)
            hooks.started = True
            hooks.num_timesteps = hooks.last_ckpt = 512
            hooks.model = SimpleNamespace(save=lambda path: events.append(('saved', Path(path).name)))
            hooks.locals = {'infos': [dict(practice_only=True, result='loss', lives_taken=1,
                                          episode=4, ep_steps=100, ep_return=2)]}
            self.assertTrue(hooks._on_step())
            self.assertEqual(events, [])
            from unittest.mock import patch
            with patch('scripts.train_ppo.safe_notify'):
                hooks._on_rollout_end()
            self.assertEqual(events, ['paused', ('saved', 'life_1_step_512.zip')])
            evidence = json.loads((folder/'milestone_policy.json').read_text())
            self.assertFalse(evidence['full_victory_verified'])
            self.assertEqual(evidence['episode'], 4)
            resumed = Hooks(env, SimpleNamespace(), folder, time.time() + 60)
            self.assertEqual(resumed.most_lives, 1)


if __name__ == '__main__':
    unittest.main()
