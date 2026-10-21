from types import SimpleNamespace
import unittest
import numpy as np
import torch
from sekirogym.envs.soldier_env import SoldierEnv,_Track,ACTION_VOCAB,GENICHIRO_ACTION_VOCAB
from sekirogym.game import CharacterState
from sekirogym.policy_transfer import adapt_action_vocabulary


class EncodingTests(unittest.TestCase):
    def test_recorded_attacks_have_distinct_encodings_in_48_features(self):
        env=SoldierEnv.__new__(SoldierEnv)
        env.action_vocab=GENICHIRO_ACTION_VOCAB
        env.t_track,env.o_track=_Track(),_Track()
        env.life,env.lives,env.last_action=1,2,0
        me=CharacterState(1,320,320,120,120,0,0,0)
        vectors=[]
        for index,move in enumerate(GENICHIRO_ACTION_VOCAB):
            boss=CharacterState(2,1598,1598,660,660,3,0,0,move)
            obs=env._obs((me,boss,True,[]))
            self.assertEqual(obs.shape,(48,))
            self.assertEqual(np.argmax(obs[9:34]),index)
            vectors.append(tuple(obs[9:34]))
        self.assertEqual(len(set(vectors)),23)


class TransferTests(unittest.TestCase):
    def model(self):
        actor=torch.nn.Sequential(torch.nn.Linear(48,8),torch.nn.Tanh())
        critic=torch.nn.Sequential(torch.nn.Linear(48,8),torch.nn.Tanh())
        optimizer=torch.optim.Adam(list(actor.parameters())+list(critic.parameters()))
        (actor(torch.ones(48)).sum()+critic(torch.ones(48)).sum()).backward()
        optimizer.step()
        return SimpleNamespace(policy=SimpleNamespace(mlp_extractor=SimpleNamespace(policy_net=actor,value_net=critic),optimizer=optimizer))

    def test_migration_preserves_other_inputs_and_resets_optimizer_columns(self):
        model=self.model()
        before=[net[0].weight.detach().clone() for net in (model.policy.mlp_extractor.policy_net,model.policy.mlp_extractor.value_net)]
        self.assertTrue(adapt_action_vocabulary(model,GENICHIRO_ACTION_VOCAB,ACTION_VOCAB))
        for old,net in zip(before,(model.policy.mlp_extractor.policy_net,model.policy.mlp_extractor.value_net)):
            weight=net[0].weight
            self.assertTrue(torch.equal(old[:,:9],weight[:,:9]))
            self.assertTrue(torch.equal(old[:,34:],weight[:,34:]))
            self.assertEqual(torch.count_nonzero(weight[:,9:34]).item(),0)
            self.assertEqual(torch.count_nonzero(model.policy.optimizer.state[weight]['exp_avg'][:,9:34]).item(),0)

    def test_resume_with_same_vocabulary_keeps_learned_weights(self):
        model=self.model()
        model.sekiro_action_vocab=list(GENICHIRO_ACTION_VOCAB)
        before=model.policy.mlp_extractor.policy_net[0].weight.detach().clone()
        self.assertFalse(adapt_action_vocabulary(model,GENICHIRO_ACTION_VOCAB,ACTION_VOCAB))
        self.assertTrue(torch.equal(before,model.policy.mlp_extractor.policy_net[0].weight))

    def test_dimension_change_is_rejected(self):
        with self.assertRaises(ValueError):
            adapt_action_vocabulary(self.model(),(3000,),ACTION_VOCAB)


if __name__=='__main__':unittest.main()
