import unittest
from unittest.mock import Mock,patch
from types import SimpleNamespace
import numpy as np
import cv2
from sekirogym.capture.menu_monitor import classify_frame,TEMPLATES,MenuReading,StableMenuState
from sekirogym.envs.tutorial_env import TutorialGenichiroEnv


class MenuTests(unittest.TestCase):
    def test_menu_state_requires_stability_and_resets_on_ambiguity(self):
        stable=StableMenuState()
        self.assertEqual(stable.update(0,10),-1)
        self.assertEqual(stable.update(0,10.2),-1)
        self.assertEqual(stable.update(0,10.4),0)
        self.assertEqual(stable.update(1,10.5),-1)
        self.assertEqual(stable.update(-1,10.7),-1)
        self.assertEqual(stable.update(1,10.8),-1)
        self.assertEqual(stable.update(1,11.2),1)

    def test_menu_interactivity_is_proven_before_any_teleport_probe(self):
        env=TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        events=[]
        env._pause=lambda state:events.append(('pause',state))
        env.verify_playable=lambda:events.append(('probe',True)) or dict(opposite=True)
        self.assertTrue(env.verify_interactive_session()['opposite'])
        self.assertEqual(events,[('pause',True),('pause',False),('probe',True),('pause',True)])
    def test_transient_stagger_requires_a_successful_retry(self):
        env=TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        env.pad=SimpleNamespace(move=Mock(),press=Mock())
        env._probe_opposite_inputs=Mock(side_effect=[RuntimeError('No verified response to opposite stick inputs'),
                                                   dict(opposite=True)])
        with patch('sekirogym.envs.tutorial_env.time.sleep'):
            proof=env.verify_playable()
        self.assertEqual(proof['attempts'],2)
        self.assertTrue(proof['opposite'])

    def test_recorded_inventory_menu_and_active_combat_are_separated(self):
        templates=np.load(TEMPLATES)
        folder=TEMPLATES.parent
        for name,expected in [('menu_holdout.jpg',1),('menu_translucent_holdout.jpg',1),('combat_holdout.jpg',0)]:
            frame=cv2.imread(str(folder/name))
            self.assertIsNotNone(frame)
            self.assertEqual(classify_frame(frame,templates)[0],expected)

    def test_fading_menu_is_blocked_instead_of_playing(self):
        templates=np.load(TEMPLATES)
        frame=cv2.imread(str(TEMPLATES.parent/'menu_holdout.jpg'))
        faded=cv2.convertScaleAbs(frame,alpha=.45)
        self.assertNotEqual(classify_frame(faded,templates)[0],0)

    def test_resume_uses_actual_state_even_when_bookkeeping_says_playing(self):
        env=TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        env.combat_ready=True;env.menu_paused=False;env._focus=Mock(return_value=True)
        env.pad=SimpleNamespace(release_all=Mock(),press=Mock(),release=Mock())
        env.menu_monitor=SimpleNamespace(read=Mock(side_effect=[MenuReading(True,1,[]),MenuReading(False,2,[])]))
        with patch('sekirogym.envs.tutorial_env.time.sleep'):env._pause(False)
        env.pad.press.assert_called_once_with('start')
        env.pad.release.assert_called_once_with('start')
        self.assertFalse(env.menu_paused)

    def test_paused_step_is_rejected_before_action_or_step_count(self):
        env=TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        env.guardian=SimpleNamespace(thread=SimpleNamespace(is_alive=lambda:True))
        env.menu_paused=False;env.steps=0;env.pad=SimpleNamespace(release_all=Mock())
        env._focus=Mock(return_value=True)
        env.menu_monitor=SimpleNamespace(read=lambda **kwargs:MenuReading(True,1,[]))
        env._apply=Mock()
        with self.assertRaisesRegex(RuntimeError,'Unexpected pause menu'):env.step(1)
        self.assertEqual(env.steps,0)
        env._apply.assert_not_called()

    def test_unavailable_menu_state_does_not_trigger_a_blind_toggle(self):
        env=TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        env.combat_ready=True;env.menu_paused=False;env._focus=Mock(return_value=True)
        env.pad=SimpleNamespace(release_all=Mock(),press=Mock(),release=Mock())
        env.menu_monitor=SimpleNamespace(read=Mock(side_effect=RuntimeError('capture unavailable')))
        with self.assertRaisesRegex(RuntimeError,'capture unavailable'):env._pause(True)
        env.pad.press.assert_not_called()
