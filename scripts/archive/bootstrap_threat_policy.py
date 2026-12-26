"""Preserve original skill, expose the recorded grab and soften exploration."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--trajectory',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--temperature',type=float,default=1.5)
    args=parser.parse_args()
    import numpy as np
    import torch
    from stable_baselines3 import PPO
    from sekirogym.imitation import trajectory_dataset
    from sekirogym.observation_history import expand_policy
    args.output.mkdir(parents=True,exist_ok=False)
    digest=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    source_hash=digest(args.source)
    source=PPO.load(args.source,device='cpu')
    model=expand_policy(source,1,grab_feature=True,temperature=args.temperature)
    data=trajectory_dataset(args.trajectory,end_seconds=52.3)
    moves={row['seconds']:row['boss']['action_id']%100_000_000
           for row in map(json.loads,args.trajectory.read_text().splitlines()) if row.get('boss')}
    grab=np.asarray([moves[t]==4100 for t in data['seconds']])
    observations=np.column_stack([data['obs'],grab.astype('float32')]).astype('float32')
    with torch.no_grad():
        old_logits=source.policy.get_distribution(torch.as_tensor(data['obs'])).distribution.logits
        expected=torch.softmax(old_logits/args.temperature,dim=-1)
        actual=model.policy.get_distribution(torch.as_tensor(observations)).distribution.probs
        error=float((expected-actual).abs().max())
        values=float((source.policy.predict_values(torch.as_tensor(data['obs']))-
                      model.policy.predict_values(torch.as_tensor(observations))).abs().max())
    if max(error,values)>1e-5 or digest(args.source)!=source_hash:
        raise RuntimeError('Unexpected migration/source mutation')
    train=~data['validation'] & ~grab
    np.savez_compressed(args.output/'prior.npz',obs=observations[train],probabilities=actual.numpy()[train])
    model.save(args.output/'seed.zip')
    restored=PPO.load(args.output/'seed.zip',device='cpu')
    np.testing.assert_array_equal(model.predict(observations,deterministic=True)[0],restored.predict(observations,deterministic=True)[0])
    report=dict(source=str(args.source),source_sha256=source_hash,seed_sha256=digest(args.output/'seed.zip'),
                prior_sha256=digest(args.output/'prior.npz'),temperature=args.temperature,features=49,
                history_length=1,prior_rows=int(train.sum()),excluded_grab_rows=int(grab.sum()),
                max_distribution_migration_error=error,max_value_error=values,
                source_steps=source.num_timesteps,source_n_updates=source._n_updates,
                limitation='One historical successful first life supplies a soft prior, not expert data or proof of improvement')
    (args.output/'seed.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
