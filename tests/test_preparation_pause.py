import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from sekirogym.envs.tutorial_env import TutorialGenichiroEnv


class PreparationPauseTests(unittest.TestCase):
    def test_first_reset_resume_does_not_require_episode_clocks(self):
        from unittest.mock import patch
        env=TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        pause=Mock();env._process_pause=pause;env._process_pause_started=10.;env.dt=.1
        env.guardian=SimpleNamespace(optimizer_paused=True)
        with patch('sekirogym.envs.tutorial_env.time.perf_counter',return_value=11.):
            env._resume_optimizer()
        pause.close.assert_called_once()
        self.assertIsNone(env._process_pause)
        self.assertFalse(env.guardian.optimizer_paused)

    def env(self,protected=True):
        env=TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        env.guardian=SimpleNamespace(protected=protected)
        env.optimizer_pause='process';env._process_pause=None
        env.pause=Mock();env._pause=Mock();env._resume_optimizer=Mock()
        return env

    def test_native_preparation_closes_actual_menu_then_suspends(self):
        env=self.env();events=[]
        env._pause.side_effect=lambda value:events.append(('menu',value))
        env.pause.side_effect=lambda **kwargs:events.append(('suspend',kwargs['reason']))
        env._pause_preparation()
        self.assertEqual(events,[('menu',False),('suspend','preparation')])
        env._process_pause=object()
        env._pause_preparation()
        self.assertEqual(len(events),2)

    def test_preparation_cannot_suspend_during_policy_combat(self):
        env=self.env(False)
        with self.assertRaisesRegex(RuntimeError,'requires protection'):env._pause_preparation()
        env.pause.assert_not_called();env._pause.assert_not_called()

    def test_resume_unfreezes_before_checking_actual_menu(self):
        env=self.env();events=[]
        env._resume_optimizer.side_effect=lambda:events.append('resume')
        env._pause.side_effect=lambda value:events.append(('menu',value))
        env._resume_preparation()
        self.assertEqual(events,['resume',('menu',False)])

    def test_completed_hit_recovers_under_protection_before_animation_freezes(self):
        env=self.env();env.reward_mode='engagement';events=[]
        env._prepare_terminal_pause=Mock(side_effect=lambda:events.append('separate-and-settle'))
        env.pause.side_effect=lambda **kwargs:events.append(kwargs['reason'])
        env._pause_completed_episode()
        self.assertEqual(events,['separate-and-settle','terminal'])
        env.guardian.protected=False
        with self.assertRaisesRegex(RuntimeError,'requires protection'):env._pause_completed_episode()


if __name__=='__main__':unittest.main()
