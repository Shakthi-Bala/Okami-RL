import unittest
import json
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from sekirogym.training_health import optimization_record, practice_milestone


class TrainingHealthTests(unittest.TestCase):
    def test_real_ppo_updates_survive_failed_menu_pause_and_reset_vector_state(self):
        import gymnasium as gym
        import numpy as np
        from stable_baselines3 import PPO
        from scripts.train_ppo import Hooks
        from unittest.mock import Mock,patch

        class ControlEnvironment(gym.Env):
            target_name='genichiro_tutorial'
            lives=1
            observation_space=gym.spaces.Box(-1,1,(48,),dtype=np.float32)
            action_space=gym.spaces.Discrete(10)
            def __init__(self):
                self.closed=False;self.resets=0;self.steps=0;self.pauses=0;self.recoveries=0
            def reset(self,*,seed=None,options=None):
                super().reset(seed=seed)
                self.resets+=1;self.closed=False
                return np.full(48,self.resets/10,dtype=np.float32),{}
            def step(self,action):
                if self.closed:raise AssertionError('Policy acted before vector reset')
                self.steps+=1
                return np.full(48,self.resets/10,dtype=np.float32),.1,False,False,{}
            def pause(self):
                self.pauses+=1
                if self.pauses==1:raise RuntimeError('Menu input rejected')
            def quiesce_for_recovery(self):
                self.closed=True;self.recoveries+=1

        with tempfile.TemporaryDirectory() as directory,patch('scripts.train_ppo.safe_notify'):
            env=ControlEnvironment()
            model=PPO('MlpPolicy',env,n_steps=8,batch_size=8,n_epochs=1,
                      policy_kwargs=dict(net_arch=[8]),device='cpu',seed=17)
            hooks=Hooks(env,SimpleNamespace(rec=SimpleNamespace(_ensure_alive=Mock())),
                        Path(directory),time.time()+60)
            model.learn(total_timesteps=16,callback=hooks)
            self.assertEqual(model._n_updates,2)
            self.assertEqual(env.steps,16)
            self.assertEqual(env.recoveries,1)
            self.assertEqual(env.resets,2)
            self.assertFalse(hooks.pending_control_recovery)
            self.assertTrue(np.allclose(model._last_obs,.2))
            self.assertTrue((Path(directory)/'latest.zip').exists())
            record=json.loads((Path(directory)/'optimization.jsonl').read_text())
            self.assertEqual(record['timesteps'],8)

    def test_rehearsal_occurs_between_rollouts_before_checkpoint_and_recovery(self):
        import numpy as np
        from scripts.train_ppo import Hooks
        from unittest.mock import Mock,patch
        events=[]
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            dataset=folder/'demo.npz'
            np.savez(dataset,obs=np.zeros((100,48),dtype=np.float32),
                     actions=np.ones(100,dtype=np.int64),validation=np.zeros(100,dtype=bool))
            hooks=Hooks(SimpleNamespace(),SimpleNamespace(),folder,time.time()+60,imitation_data=dataset)
            hooks.started=True;hooks.num_timesteps=256;hooks.pending_control_recovery=True
            vector=SimpleNamespace(num_envs=1,reset=lambda:events.append('reset'))
            hooks.model=SimpleNamespace(save=lambda path:events.append('save'),
                                        logger=SimpleNamespace(name_to_value={}),get_env=lambda:vector)
            with patch('sekirogym.imitation.rehearse',side_effect=lambda *a,**k:events.append('rehearse') or dict(steps=k['steps'])) as rehearsal:
                hooks._on_rollout_start()
            self.assertEqual(rehearsal.call_args.kwargs['steps'],4)
            self.assertEqual(events,['rehearse','save','reset'])
            self.assertEqual(json.loads((folder/'imitation.jsonl').read_text())['timesteps'],256)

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
