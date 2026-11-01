"""Rehearse recorded successful behavior without changing action semantics."""
import json
from pathlib import Path
import numpy as np
import torch
from sekirogym.envs.soldier_env import SoldierEnv, _Track, GENICHIRO_ACTION_VOCAB
from sekirogym.game import CharacterState


def trajectory_dataset(path, *, end_seconds):
    """Reconstruct pre-action observations; exclude the unsuccessful second life.

    Older logs omit nearby actors. The caller must measure source-policy action
    agreement and reject mismatched reconstructions rather than assume exactness.
    """
    env=SoldierEnv.__new__(SoldierEnv)
    env.action_vocab=GENICHIRO_ACTION_VOCAB
    env.t_track,env.o_track=_Track(),_Track()
    env.life,env.lives,env.last_action=1,1,0
    observations=[];actions=[];seconds=[]
    for line in Path(path).read_text().splitlines():
        row=json.loads(line);t=row['seconds']
        if t>=end_seconds or row.get('observed_phase',1)!=1:break
        if not row.get('player') or not row.get('boss') or 'action' not in row:continue
        action=row['action']
        if not 0<=action<10:raise ValueError('Invalid recorded action')
        cur=(CharacterState(**row['player']),CharacterState(**row['boss']),row['locked'],[])
        observations.append(env._obs(cur,now=t));actions.append(action);seconds.append(t)
        # The recorded row's action follows observation construction in fight().
        env.last_action=action
    obs=np.asarray(observations,dtype=np.float32)
    acts=np.asarray(actions,dtype=np.int64);times=np.asarray(seconds)
    if len(obs)<100 or obs.shape[1:]!=(48,):raise ValueError('Insufficient demonstration data')
    # Hold out contiguous five-second blocks, not random adjacent frames.
    validation=(times//5).astype(int)%5==4
    if validation.sum()<20 or (~validation).sum()<50:raise ValueError('Insufficient temporal holdout')
    return dict(obs=obs,actions=acts,seconds=times,validation=validation)


def actor_metrics(model, observations, actions):
    obs=torch.as_tensor(observations,device=model.device)
    labels=torch.as_tensor(actions,device=model.device)
    with torch.no_grad():
        dist=model.policy.get_distribution(obs)
        return dict(nll=float(-dist.log_prob(labels).mean()),
                    accuracy=float((dist.distribution.logits.argmax(-1)==labels).float().mean()))


def rehearse(model, observations, actions, *, learning_rate=1e-5, steps=1, seed=0):
    """Actor-only auxiliary updates between PPO rollouts; critic remains untouched."""
    if len(observations)!=len(actions) or not len(actions):raise ValueError('Invalid imitation batch')
    if not np.isfinite(observations).all():raise ValueError('Nonfinite observations')
    rng=np.random.default_rng(seed);optimizer=model.policy.optimizer
    rates=[g['lr'] for g in optimizer.param_groups]
    losses=[]
    try:
        for group in optimizer.param_groups:group['lr']=learning_rate
        for _ in range(steps):
            index=rng.choice(len(actions),min(128,len(actions)),replace=False)
            obs=torch.as_tensor(observations[index],device=model.device)
            labels=torch.as_tensor(actions[index],device=model.device)
            optimizer.zero_grad(set_to_none=True)
            loss=-model.policy.get_distribution(obs).log_prob(labels).mean()
            if not torch.isfinite(loss):raise ValueError('Nonfinite imitation loss')
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.policy.parameters(),.5)
            optimizer.step();losses.append(float(loss.detach()))
    finally:
        optimizer.zero_grad(set_to_none=True)
        for group,rate in zip(optimizer.param_groups,rates):group['lr']=rate
    return dict(steps=steps,mean_nll=float(np.mean(losses)),learning_rate=learning_rate)
