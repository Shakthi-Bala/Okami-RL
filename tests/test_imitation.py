import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
import torch
from sekirogym.imitation import trajectory_dataset,actor_metrics,rehearse


class ImitationTests(unittest.TestCase):
    def test_reconstruction_uses_previous_action_and_excludes_second_life(self):
        actor=dict(handle=1,hp=320,hp_max=320,posture=120,posture_max=120,
                   x=0,y=0,z=0,action_id=790010)
        boss=dict(actor,handle=2,hp=1598,hp_max=1598,posture=660,posture_max=660,x=3,action_id=3003)
        rows=[dict(seconds=n/10,player=actor,boss=boss,locked=True,
                   action=n%10,observed_phase=1 if n<300 else 2) for n in range(400)]
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'states.jsonl'
            path.write_text('\n'.join(json.dumps(r) for r in rows))
            data=trajectory_dataset(path,end_seconds=40)
        self.assertEqual(data['obs'].shape,(300,48))
        self.assertEqual(data['obs'][2,38],1)  # row 2 sees row 1's action, not row 2's label
        self.assertEqual(data['obs'][2,39],0)
        self.assertAlmostEqual(float(data['obs'][2,7]),.1)
        self.assertTrue(data['validation'][200:250].all())
        self.assertFalse(data['validation'][150:200].any())

    def test_auxiliary_learning_changes_actor_without_touching_critic_or_ppo_rate(self):
        import gymnasium as gym
        from stable_baselines3 import PPO
        env=gym.make('CartPole-v1')
        try:
            model=PPO('MlpPolicy',env,n_steps=8,batch_size=8,seed=9,device='cpu',
                      policy_kwargs=dict(net_arch=[8]))
            original={k:v.clone() for k,v in model.policy.state_dict().items()}
            rates=[g['lr'] for g in model.policy.optimizer.param_groups]
            obs=np.zeros((100,4),dtype=np.float32);actions=np.ones(100,dtype=np.int64)
            before=actor_metrics(model,obs,actions)['nll']
            rehearse(model,obs,actions,learning_rate=.001,steps=20)
            self.assertLess(actor_metrics(model,obs,actions)['nll'],before)
            changed=[]
            for key,value in model.policy.state_dict().items():
                if 'value_net' in key:self.assertTrue(torch.equal(original[key],value),key)
                if not torch.equal(original[key],value):changed.append(key)
            self.assertTrue(changed)
            self.assertEqual([g['lr'] for g in model.policy.optimizer.param_groups],rates)
            self.assertEqual(model.num_timesteps,0)
            self.assertEqual(model._n_updates,0)
        finally:env.close()


if __name__=='__main__':unittest.main()
