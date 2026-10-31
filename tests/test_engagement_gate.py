import dataclasses
import unittest
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

from sekirogym.engagement_gate import assess,adaptation,performance_check
from sekirogym.envs.combat_reward import combat_reward,disengagement_steps
from sekirogym.game import CharacterState


class EngagementGateTests(unittest.TestCase):
    def report(self,**updates):
        row=dict(controller='candidate',lock_fraction=1.,engaged_fraction=.0022,
                 peak_hp_damage=0.,peak_posture_pressure=0.,lives_taken=0,
                 action_counts=[0,0,0,0,0,0,13,1787,0,0])
        row.update(updates)
        return dict(completed=True,checkpoint_restored=True,rows=[row.copy(),row.copy()])

    def test_previous_zero_damage_strafe_pattern_is_rejected(self):
        result=assess(self.report(),'candidate')
        self.assertEqual(result['status'],'reject')
        self.assertEqual(result['attacks'],0)

    def test_real_posture_progress_can_pass_without_rewarding_attack_presses(self):
        self.assertEqual(assess(self.report(engaged_fraction=.9,peak_posture_pressure=.25),'candidate')['status'],
                         'engaging')
        self.assertEqual(assess(self.report(engaged_fraction=.9),'candidate')['status'],'reject')

    def test_capture_or_lock_failure_does_not_reject_a_policy(self):
        report=self.report();report['completed']=False
        self.assertEqual(assess(report,'candidate')['status'],'inconclusive')
        self.assertEqual(assess(self.report(lock_fraction=.4),'candidate')['status'],'inconclusive')

    def test_first_life_success_takes_priority_over_time_spent_retreating(self):
        result=assess(self.report(lives_taken=1,engaged_fraction=.4),'candidate')
        self.assertEqual(result['status'],'engaging')

    def test_adjustment_is_bounded_and_repeated_failure_stops(self):
        first=adaptation(1,.00005,.01)
        self.assertFalse(first['stop']);self.assertEqual(first['learning_rate'],.000025)
        self.assertGreaterEqual(first['entropy'],.02)
        self.assertTrue(adaptation(2,first['learning_rate'],first['entropy'])['stop'])

    def test_engaged_losing_plateau_is_rejected_after_three_checks(self):
        row=assess(self.report(engaged_fraction=.98,peak_hp_damage=.1,
                               peak_posture_pressure=.2),'candidate')
        history={}
        for n in range(3):
            result,history=performance_check(row,row,history)
            self.assertEqual(result['status'],'reject' if n==2 else 'engaging')
        self.assertEqual(history['stale_checks'],3)

    def test_pressure_gain_resets_patience_but_cannot_drift_to_lower_baseline(self):
        parent=assess(self.report(engaged_fraction=.98,peak_hp_damage=.1,
                                  peak_posture_pressure=.2),'candidate')
        better=dict(parent,hp_damage=.25)
        result,history=performance_check(better,parent,{'stale_checks':2})
        self.assertTrue(result['improved']);self.assertEqual(history['stale_checks'],0)
        for _ in range(3):result,history=performance_check(parent,parent,history)
        self.assertEqual(result['status'],'reject')
        self.assertAlmostEqual(history['best_pressure'],.35)

    def test_incomplete_parent_does_not_count_toward_plateau(self):
        parent=dict(status='inconclusive')
        result,history=performance_check(dict(status='engaging'),parent,{'stale_checks':2})
        self.assertEqual(result['status'],'inconclusive')
        self.assertEqual(history,{'stale_checks':2})

    def test_reproduced_life_success_and_lost_parent_success(self):
        parent=assess(self.report(lives_taken=1,engaged_fraction=.98,
                                  peak_hp_damage=.5,peak_posture_pressure=1),'candidate')
        result,history=performance_check(parent,parent,{'stale_checks':2})
        self.assertEqual(result['status'],'engaging');self.assertEqual(history['stale_checks'],0)
        result,_=performance_check(dict(parent,lives_taken=0),parent,{})
        self.assertEqual(result['status'],'reject')

    def test_nearby_combat_resets_disengagement_clock(self):
        self.assertEqual(disengagement_steps(29,4,'engagement'),0)
        self.assertEqual(disengagement_steps(29,17,'engagement'),30)
        self.assertEqual(disengagement_steps(29,17,'net-posture'),0)

    def test_discounted_far_escape_penalty_exceeds_immediate_large_damage_loss(self):
        player=CharacterState(1,320,320,120,120,-17,0,0)
        boss=CharacterState(2,1598,1598,660,660,0,0,0)
        tick,_=combat_reward(player,boss,player,boss,7,0,mode='engagement')
        escape=sum(.995**n*tick for n in range(30))-8*.995**29
        self.assertLess(escape,-(5+4*.8))
        pressed,_=combat_reward(dataclasses.replace(player,x=3),boss,
                               dataclasses.replace(player,x=3),boss,1,0,mode='engagement')
        self.assertLess(pressed,0)

    def test_rejected_checkpoint_restores_actual_parent_weights_and_keeps_step_count(self):
        import gymnasium as gym
        import torch
        from stable_baselines3 import PPO
        from scripts import supervise_tutorial as supervisor
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);folder=root/'runs/candidate';folder.mkdir(parents=True)
            parent=folder/'parent.zip'
            env=gym.make('CartPole-v1')
            try:
                model=PPO('MlpPolicy',env,n_steps=8,batch_size=4,device='cpu')
                model.save(parent)
                expected={k:v.clone() for k,v in model.policy.state_dict().items()}
                with torch.no_grad():
                    for parameter in model.policy.parameters():parameter.add_(1)
                model.num_timesteps=2048;model.save(folder/'latest.zip')
                model.save(folder/'engaging_policy.zip')  # A non-winning health reference must not replace the protected parent.
                state=dict(loss_hp_fraction=.35,reward_mode='engagement',session_date='2026-10-27',
                           initial_checkpoint=str(parent),protected_reference=str(parent),engagement_check_seconds=60,
                           effective_learning_rate=.00005,effective_entropy=.01)
                report=self.report()
                for row in report['rows']:row['controller']=str(folder/'latest.zip')
                class Child:
                    pid=123
                    def __init__(self,command,**kwargs):
                        assert float(command[command.index('--seconds')+1])==60
                        output=Path(command[command.index('--output')+1])
                        (output/'benchmark.json').write_text(json.dumps(report))
                with patch.object(supervisor,'ROOT',root),patch.object(supervisor.subprocess,'Popen',Child), \
                        patch.object(supervisor,'alive',return_value=False),patch.object(supervisor,'post'):
                    result=supervisor.engagement_check(folder,state,1e20,folder/'STOP')
                restored=PPO.load(folder/'latest.zip',device='cpu')
                self.assertEqual(result['status'],'reject')
                self.assertEqual(restored.num_timesteps,2048)
                self.assertTrue(all(torch.equal(v,restored.policy.state_dict()[k]) for k,v in expected.items()))
                self.assertEqual(state['effective_learning_rate'],.000025)
                self.assertTrue(Path(result['candidate_archive']['path']).is_file())
            finally:env.close()


if __name__=='__main__':unittest.main()
