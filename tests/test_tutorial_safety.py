"""Safety checks for continuous tutorial control, without game inputs."""
import dataclasses
import time
import types
import unittest
from unittest.mock import patch
from sekirogym.game import CharacterState
from sekirogym.envs.tutorial_env import TutorialGuard,TutorialGenichiroEnv
class FakeMemory:
    def __init__(self):
        self._chr_cache={}
        self.player=CharacterState(1,320,320,120,120,0,0,0)
        self.boss=CharacterState(0x1000C032,1598,1598,660,660,3,0,0)
    def read_player(self): return self.player
    def read_chr_by_handle(self,h): return self.boss
    def player_ins(self): return 1
    def find_chr(self,h): return 2
    def set_hp_posture(self,c,hp=None,posture=None):
        state=self.player if c==1 else self.boss
        updates={k:v for k,v in dict(hp=hp,posture=posture).items() if v is not None}
        if c==1:self.player=dataclasses.replace(state,**updates)
        else:self.boss=dataclasses.replace(state,**updates)
        return True
    def close(self):pass
class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.fake=FakeMemory()
        with patch('sekirogym.envs.tutorial_env.SekiroMemory',return_value=self.fake):
            self.guard=TutorialGuard(types.SimpleNamespace(mem=types.SimpleNamespace(pid=1)),2)
        self.guard.protected=False
    def tearDown(self):self.guard.close()
    def wait(self):
        until=time.monotonic()+1
        while not self.guard.outcome and time.monotonic()<until:time.sleep(.005)
        self.assertIsNotNone(self.guard.outcome)
    def test_damage_threshold_counts_loss_and_restores(self):
        self.fake.player=dataclasses.replace(self.fake.player,hp=220)
        self.wait();self.assertEqual(self.guard.outcome,'loss');self.assertEqual(self.fake.player.hp,320)
        self.assertEqual(self.guard.terminal_player.hp,220)
    def test_death_is_not_falsely_revived(self):
        self.fake.player=dataclasses.replace(self.fake.player,hp=0)
        self.wait();self.assertEqual(self.guard.outcome,'died');self.assertEqual(self.fake.player.hp,0)
    def test_posture_break_counts_simulated_win(self):
        self.fake.boss=dataclasses.replace(self.fake.boss,posture=0)
        self.wait();self.assertEqual(self.guard.outcome,'win');self.assertEqual(self.fake.boss.posture,660)

    def test_hp_finish_is_not_cut_off_at_fifteen_percent(self):
        self.fake.boss=dataclasses.replace(self.fake.boss,hp=100)
        time.sleep(.025)
        self.assertIsNone(self.guard.outcome)
        self.assertEqual(self.fake.boss.hp,100)
        self.fake.boss=dataclasses.replace(self.fake.boss,hp=1)
        self.wait()
        self.assertEqual(self.guard.outcome,'win')
        self.assertEqual(self.guard.life_events,1)
        self.assertEqual(self.fake.boss.hp,1598)
    def test_missing_player_requires_recovery(self):
        self.fake.player=None
        self.wait();self.assertEqual(self.guard.outcome,'lost_player')
    def test_two_life_practice_preserves_player_damage_on_first_break(self):
        self.guard.lives=2
        self.fake.player=dataclasses.replace(self.fake.player,hp=250)
        self.fake.boss=dataclasses.replace(self.fake.boss,posture=0)
        until=time.monotonic()+1
        while self.guard.life_events<1 and time.monotonic()<until:time.sleep(.005)
        self.assertEqual(self.guard.life_events,1)
        self.assertIsNone(self.guard.outcome)
        self.assertFalse(self.guard.protected)
        self.assertEqual(self.fake.player.hp,250)
        self.assertEqual(self.fake.boss.posture,660)
        self.guard.grace_until=time.monotonic()-1
        # A lingering stagger must not count as taking the second life.
        self.fake.boss=dataclasses.replace(self.fake.boss,posture=0)
        time.sleep(.025)
        self.assertEqual(self.guard.life_events,1)
        self.assertIsNone(self.guard.outcome)
        until=time.monotonic()+1
        while not self.guard.break_armed and time.monotonic()<until:time.sleep(.005)
        self.assertTrue(self.guard.break_armed)
        self.fake.boss=dataclasses.replace(self.fake.boss,posture=0)
        self.wait()
        self.assertEqual(self.guard.outcome,'win')
        self.assertEqual(self.guard.life_events,2)
    def test_configurable_loss_threshold(self):
        self.guard.loss_hp_fraction=.35
        self.fake.player=dataclasses.replace(self.fake.player,hp=200)
        time.sleep(.025)
        self.assertIsNone(self.guard.outcome)
        self.fake.player=dataclasses.replace(self.fake.player,hp=100)
        self.wait()
        self.assertEqual(self.guard.outcome,'loss')


class PauseClockTests(unittest.TestCase):
    def test_terminal_pause_separation_cannot_act_during_policy_combat(self):
        from unittest.mock import Mock
        env=TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        env.guardian=types.SimpleNamespace(protected=False)
        env.pad=types.SimpleNamespace(press=Mock())
        with self.assertRaisesRegex(RuntimeError,'requires protection'):env._prepare_terminal_pause()
        env.pad.press.assert_not_called()

    def test_terminal_pause_uses_verified_preparation_point_and_keeps_terminal_sample(self):
        from unittest.mock import Mock
        env=TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        env.guardian=types.SimpleNamespace(protected=True)
        env.home=(-394.,-43.85,188.);env.start=(-390.,-43.7,188.);env.target_ins=2
        me=CharacterState(1,320,320,120,120,-390.,-43.7,188.)
        boss=CharacterState(2,1598,1598,660,660,*env.home)
        env._read=lambda:(me,boss,True,[])
        env.prev=object();terminal=env.prev
        env.game=types.SimpleNamespace(set_position=Mock(return_value=True),set_player_position=Mock(return_value=True))
        env.pad=types.SimpleNamespace(press=Mock(),release_all=Mock())
        with patch('sekirogym.envs.tutorial_env.time.sleep'):
            self.assertTrue(env._prepare_terminal_pause())
        env.game.set_position.assert_called_once_with(2,*env.home)
        env.game.set_player_position.assert_called_once_with(-372.168,-46.284,184.530)
        self.assertIs(env.prev,terminal)

    def test_post_probe_lock_recovers_without_reloading_the_game(self):
        from unittest.mock import Mock
        from pathlib import Path
        env=TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        env.guardian=types.SimpleNamespace(protected=True)
        env.stop_file=Path('__nonexistent_reset_stop__')
        player=CharacterState(1,320,320,120,120,0,0,0)
        boss=CharacterState(2,1598,1598,660,660,4,0,0)
        unlocked=(player,boss,False,[]);locked=(player,boss,True,[])
        env.pad=types.SimpleNamespace(tap=Mock())
        env._read=Mock(side_effect=[unlocked,locked])
        with patch('sekirogym.envs.tutorial_env.time.sleep'):
            self.assertEqual(env._ensure_reset_lock(unlocked),locked)
        self.assertEqual(env.pad.tap.call_count,2)

    def test_post_probe_recovery_cannot_write_or_act_during_policy_combat(self):
        from unittest.mock import Mock
        env=TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        env.guardian=types.SimpleNamespace(protected=False)
        env.pad=types.SimpleNamespace(tap=Mock())
        with self.assertRaisesRegex(RuntimeError,'preparation protection'):
            env._ensure_reset_lock((None,None,False,[]))
        env.pad.tap.assert_not_called()

    def test_learner_pause_does_not_age_the_observed_boss_move(self):
        from sekirogym.envs.soldier_env import _Track
        from unittest.mock import Mock
        env=TutorialGenichiroEnv.__new__(TutorialGenichiroEnv)
        env.combat_ready=True;env.menu_paused=False
        env._focus=Mock(return_value=True)
        env.pad=types.SimpleNamespace(release_all=Mock(),tap=Mock())
        env.t_track=_Track(action_id=3000,since=95)
        env.o_track=_Track(action_id=3001,since=96)
        with patch('sekirogym.envs.tutorial_env.time.perf_counter',side_effect=[100,110]), \
                patch('sekirogym.envs.tutorial_env.time.sleep'):
            env._sync_pause_clock(True)
            env._sync_pause_clock(False)
        self.assertEqual(env.t_track.update(3000,110),5)
        self.assertEqual(env.o_track.update(3001,110),4)
if __name__=='__main__':unittest.main()
