import tempfile
import unittest
from pathlib import Path
import gymnasium as gym
import numpy as np
import torch
import time
import json
from types import SimpleNamespace
from unittest.mock import Mock,patch
from stable_baselines3 import PPO
from sekirogym.observation_history import expand_policy,configure_history
from sekirogym.policy_prior import stabilize_actor
from sekirogym.envs.soldier_env import SoldierEnv,_Track,GENICHIRO_ACTION_VOCAB
from sekirogym.game import CharacterState
from sekirogym.envs.combat_reward import combat_reward


class PriorTests(unittest.TestCase):
    def test_failed_game_cleanup_still_stops_recording(self):
        from scripts.train_ppo import save_and_close
        model=SimpleNamespace(save=Mock())
        env=SimpleNamespace(close=Mock(side_effect=RuntimeError('game cleanup failed')))
        recorder=SimpleNamespace(close=Mock())
        with self.assertRaisesRegex(RuntimeError,'game cleanup failed'):
            save_and_close(model,env,recorder,Path('latest.zip'))
        recorder.close.assert_called_once()

    def model(self):
        class Env(gym.Env):
            observation_space=gym.spaces.Box(-1.,1.,(48,),np.float32)
            action_space=gym.spaces.Discrete(10)
        return PPO('MlpPolicy',Env(),n_steps=8,batch_size=8,policy_kwargs=dict(net_arch=[8,8]),device='cpu')

    def test_new_grab_feature_is_distinct_and_roundtrips_with_temperature(self):
        source=self.model()
        model=expand_policy(source,1,grab_feature=True,temperature=1.5)
        obs=torch.randn(16,49)
        with torch.no_grad():
            old=source.policy.get_distribution(obs[:,:48]).distribution.logits
            torch.testing.assert_close(torch.softmax(old/1.5,-1),model.policy.get_distribution(obs).distribution.probs)
            torch.testing.assert_close(source.policy.predict_values(obs[:,:48]),model.policy.predict_values(obs))
        self.assertEqual(torch.count_nonzero(model.policy.mlp_extractor.policy_net[0].weight[:,-1]).item(),0)
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'seed.zip';model.save(path);loaded=PPO.load(path,device='cpu')
            self.assertTrue(loaded.sekiro_grab_feature)
            self.assertEqual(loaded.policy.temperature,1.5)
            np.testing.assert_array_equal(model.predict(obs.numpy(),deterministic=True)[0],loaded.predict(obs.numpy(),deterministic=True)[0])

    def test_prior_reduces_actor_drift_without_changing_critic_or_ppo_lr(self):
        model=expand_policy(self.model(),1,grab_feature=True,temperature=1.5)
        observations=np.random.default_rng(5).normal(size=(100,49)).astype('float32')
        observations[:,-1]=0
        with torch.no_grad():prior=model.policy.get_distribution(torch.as_tensor(observations)).distribution.probs.numpy().copy()
        with torch.no_grad():model.policy.action_net.bias[1]+=3
        critic={name:value.clone() for name,value in model.policy.state_dict().items() if name.startswith(('value_net','mlp_extractor.value_net'))}
        rate=model.policy.optimizer.param_groups[0]['lr']
        result=stabilize_actor(model,observations,prior,steps=20,learning_rate=.01)
        self.assertLess(result['kl_after'],result['kl_before'])
        self.assertEqual(model.policy.optimizer.param_groups[0]['lr'],rate)
        for name,value in critic.items():torch.testing.assert_close(value,model.policy.state_dict()[name],rtol=0,atol=0)

    def test_grab_feature_and_defensive_reward_do_not_depend_on_legacy_attack_flag(self):
        env=SoldierEnv.__new__(SoldierEnv)
        env.action_vocab=GENICHIRO_ACTION_VOCAB;env.t_track,env.o_track=_Track(),_Track()
        env.life,env.lives,env.last_action=1,1,0
        configure_history(env,1,True)
        me=CharacterState(1,320,320,120,120,0,0,0)
        grab=CharacterState(2,1598,1598,660,660,3,0,0,4100)
        self.assertFalse(grab.attacking)
        self.assertEqual(env._obs((me,grab,True,[])).shape,(49,))
        self.assertEqual(env._obs((me,grab,True,[]))[-1],1)
        _,components=combat_reward(me,grab,me,grab,4,5,mode='engagement')
        self.assertEqual(components['evasion_spam_cost'],0)

    def test_real_ppo_hook_checks_soft_prior_between_rollouts(self):
        from scripts.train_ppo import Hooks
        class Env(gym.Env):
            observation_space=gym.spaces.Box(-1.,1.,(49,),np.float32)
            action_space=gym.spaces.Discrete(10)
            target_name='genichiro_tutorial'
            lives=1
            pause=Mock()
            def reset(self,*,seed=None,options=None):
                super().reset(seed=seed)
                return np.zeros(49,np.float32),{}
            def step(self,action):return np.zeros(49,np.float32),float(action==1),False,False,{}
        model=expand_policy(self.model(),1,grab_feature=True,temperature=1.5)
        env=Env();model.set_env(env)
        observations=np.zeros((64,49),np.float32)
        with torch.no_grad():prob=model.policy.get_distribution(torch.as_tensor(observations)).distribution.probs.numpy()
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory);path=folder/'prior.npz'
            np.savez_compressed(path,obs=observations,probabilities=prob)
            tracker=SimpleNamespace(rec=SimpleNamespace(_ensure_alive=Mock()))
            hooks=Hooks(env,tracker,folder,time.time()+60,prior_data=path)
            with patch('scripts.train_ppo.safe_notify'):model.learn(16,callback=hooks)
            records=[json.loads(row) for row in (folder/'policy_prior.jsonl').read_text().splitlines()]
            self.assertEqual(records[0]['timesteps'],8)
            self.assertTrue(records[0]['within_target'])
            self.assertTrue((folder/'latest.zip').exists())


if __name__=='__main__':unittest.main()
