"""Safety checks for continuous tutorial control, without game inputs."""
import dataclasses
import time
import types
import unittest
from unittest.mock import patch
from sekirogym.game import CharacterState
from sekirogym.envs.tutorial_env import TutorialGuard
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
    def test_death_is_not_falsely_revived(self):
        self.fake.player=dataclasses.replace(self.fake.player,hp=0)
        self.wait();self.assertEqual(self.guard.outcome,'died');self.assertEqual(self.fake.player.hp,0)
    def test_only_posture_break_counts_win(self):
        self.fake.boss=dataclasses.replace(self.fake.boss,posture=0)
        self.wait();self.assertEqual(self.guard.outcome,'win');self.assertEqual(self.fake.boss.posture,660)
    def test_missing_player_requires_recovery(self):
        self.fake.player=None
        self.wait();self.assertEqual(self.guard.outcome,'lost_player')
if __name__=='__main__':unittest.main()
