import dataclasses
import unittest
from sekirogym.game import CharacterState
from sekirogym.envs.combat_reward import combat_reward


class CombatRewardTests(unittest.TestCase):
    def setUp(self):
        self.player=CharacterState(1,320,320,120,120,0,0,0)
        self.boss=CharacterState(2,1598,1598,660,660,3,0,0,3000)

    def test_successful_deflection_with_player_posture_cost_is_rewarded(self):
        me=dataclasses.replace(self.player,posture=85)
        boss=dataclasses.replace(self.boss,posture=630)
        reward,parts=combat_reward(self.player,self.boss,me,boss,2,0)
        self.assertGreater(reward,0)
        self.assertGreater(parts['took_post'],0)
        self.assertEqual(parts['posture_break_cost'],0)

    def test_attack_button_without_damage_has_no_positive_bonus(self):
        reward,_=combat_reward(self.player,self.boss,self.player,self.boss,1,0)
        self.assertLess(reward,0)

    def test_idle_evasion_spam_is_costlier_than_an_incoming_attack_dodge(self):
        idle=dataclasses.replace(self.boss,action_id=40000)
        spam,_=combat_reward(self.player,idle,self.player,idle,4,10)
        dodge,_=combat_reward(self.player,self.boss,self.player,self.boss,4,10)
        self.assertLess(spam,dodge)

    def test_retreat_is_costlier_than_engagement(self):
        far=dataclasses.replace(self.player,x=-12)
        near,_=combat_reward(self.player,self.boss,self.player,self.boss,0,0)
        away,_=combat_reward(far,self.boss,far,self.boss,0,0)
        self.assertLess(away,near)
