import unittest
from unittest.mock import Mock,patch
from types import SimpleNamespace
import numpy as np
import cv2
import dataclasses
import itertools
from sekirogym.capture.menu_monitor import classify_frame,TEMPLATES,MenuReading,StableMenuState
from sekirogym.envs.tutorial_env import TutorialGenichiroEnv


class MenuTests(unittest.TestCase):
    def _combat_env(self):
        from sekirogym.game import CharacterState
        from sekirogym.envs.tutorial_env import BOSS_HANDLE
        env=TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        player=CharacterState(1,320,320,120,120,1,0,0)
        boss=CharacterState(BOSS_HANDLE,1598,1598,660,660,0,0,0)
        env.prev=(player,boss,True,[])
        env._read=lambda:(dataclasses.replace(player,hp=240),boss,True,[])
        env.guardian=SimpleNamespace(thread=SimpleNamespace(is_alive=lambda:True),
                                     protected=False,outcome=None,terminal_player=None,life_events=0)
        env.menu_paused=True;env._pause=Mock();env.assert_playing=Mock();env._apply=Mock()
        env.game=SimpleNamespace(target_handle=lambda:BOSS_HANDLE)
        env._obs=lambda cur:[]
        env.steps=1;env.dt=.1;env.last_action=0;env.evasion_run=0
        env.action_counts=[0]*10;env.life=env.lives=1;env.reward_mode='net-posture'
        env.reward_audit=dict.fromkeys(('posture_credit','hp_credit','hp_loss_cost','recovery_cost',
                                       'other_cost','boundary_adjustment'),0.)
        env.combat_totals=dict.fromkeys(('dealt_hp','dealt_post','took_hp'),0.)
        env.locked_steps=env.engaged_steps=env.attack_steps=env.known_attack_steps=0
        env.action_vocab=();env.loss_hp_fraction=.35;env.max_steps=600
        env.start=env.home=(0,0,0);env.zone=boss;env.leash=45;env.ep_return=0
        return env

    def test_prolonged_disengagement_is_a_failure_without_timeout_bootstrapping(self):
        env=self._combat_env()
        env.menu_paused=False;env.reward_mode='engagement';env.disengaged_steps=29
        env.episode=1;env.ep_start=0;env.recoveries=1
        env.pad=SimpleNamespace(release_all=Mock());env.on_episode_end=Mock()
        player,boss=env.prev[:2]
        env._read=lambda:(dataclasses.replace(player,x=9),boss,True,[])
        with patch('sekirogym.envs.tutorial_env.time.perf_counter',side_effect=itertools.count(1)):
            env.t_next=0
            _,reward,terminated,truncated,info=env.step(7)
        self.assertTrue(terminated)
        self.assertFalse(truncated)
        self.assertEqual(info['result'],'disengaged')
        self.assertLess(reward,-8)
        self.assertTrue(env.guardian.protected)

    def test_episode_media_is_requested_before_waiting_for_pause(self):
        env=self._combat_env()
        env.menu_paused=False;env.loss_hp_fraction=.9
        env.episode=1;env.ep_start=0;env.recoveries=1
        env.pad=SimpleNamespace(release_all=Mock())
        events=[]
        env.on_episode_end=lambda info:events.append(('capture',info['result']))
        env._pause=lambda paused:events.append(('pause',paused))
        with patch('sekirogym.envs.tutorial_env.time.perf_counter',side_effect=itertools.count(1)):
            env.t_next=0
            _,_,terminated,_,_=env.step(0)
        self.assertTrue(terminated)
        self.assertEqual(events,[('capture','loss'),('pause',True)])

    def test_terminal_observation_is_frozen_before_preparation_and_menu_time(self):
        env=self._combat_env()
        env.menu_paused=False;env.loss_hp_fraction=.9;env.reward_mode='engagement'
        env.episode=1;env.ep_start=0;env.recoveries=1
        env.pad=SimpleNamespace(release_all=Mock())
        events=[];terminal_observation=object()
        env._obs=lambda cur:events.append('observation') or terminal_observation
        env.on_episode_end=lambda info:events.append('capture')
        env._prepare_terminal_pause=lambda:events.append('prepare')
        env._pause=lambda paused:events.append('pause')
        with patch('sekirogym.envs.tutorial_env.time.perf_counter',side_effect=itertools.count(1)):
            env.t_next=0
            observed,_,terminated,_,_=env.step(0)
        self.assertTrue(terminated)
        self.assertIs(observed,terminal_observation)
        self.assertEqual(events,['observation','capture','prepare','pause'])

    def test_damage_during_menu_transition_remains_in_combat_reward(self):
        env=self._combat_env()
        with patch('sekirogym.envs.tutorial_env.time.perf_counter',side_effect=itertools.count(1)):
            _,reward,terminated,truncated,info=env.step(0)
        self.assertFalse(terminated or truncated)
        self.assertEqual(info['took_hp'],.25)
        self.assertAlmostEqual(reward,-1.002)

    def test_completed_episode_is_returned_when_its_menu_pause_fails(self):
        env=self._combat_env()
        env.menu_paused=False;env.loss_hp_fraction=.9
        env.episode=1;env.ep_start=0;env.recoveries=1
        env.pad=SimpleNamespace(release_all=Mock())
        env.on_episode_end=Mock();env._pause=Mock(side_effect=RuntimeError('Menu rejected'))
        with patch('sekirogym.envs.tutorial_env.time.perf_counter',side_effect=itertools.count(1)):
            env.t_next=0
            _,_,terminated,_,info=env.step(0)
        self.assertTrue(terminated)
        self.assertEqual(info['result'],'loss')
        self.assertTrue(info['control_recovery_required'])
        self.assertTrue(env.need_restart)
        env.on_episode_end.assert_called_once()

    def test_quiesce_closes_memory_and_capture_before_restoring_save(self):
        env=TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        events=[]
        env.pad=SimpleNamespace(release_all=lambda:events.append('inputs'))
        env.guardian=SimpleNamespace(close=lambda:events.append('guardian'))
        env.menu_monitor=SimpleNamespace(close=lambda:events.append('capture'))
        env.game=SimpleNamespace(close=lambda:events.append('memory'))
        with patch('sekirogym.envs.tutorial_env.restore_checkpoint',side_effect=lambda:events.append('restore')):
            env.quiesce_for_recovery()
        self.assertEqual(events,['inputs','guardian','capture','memory','restore'])
        self.assertTrue(env.need_restart)
        self.assertFalse(env.combat_ready or env.menu_paused)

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
