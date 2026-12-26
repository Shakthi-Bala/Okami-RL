"""Expand a preserved policy with initially neutral causal history inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--length', type=int, default=6)
    args = parser.parse_args()
    from stable_baselines3 import PPO
    import numpy as np
    import torch
    from sekirogym.observation_history import expand_policy
    if args.output.exists():
        parser.error('Output already exists; preserve the existing checkpoint')
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    before = digest(args.source)
    source = PPO.load(args.source, device='cpu')
    model = expand_policy(source, args.length)
    random = np.random.default_rng(20261103)
    stacked = random.uniform(-1, 1, (256, 48 * args.length)).astype('float32')
    with torch.no_grad():
        old = torch.from_numpy(stacked[:, -48:])
        new = torch.from_numpy(stacked)
        original_logits = source.policy.get_distribution(old).distribution.logits
        new_logits = model.policy.get_distribution(new).distribution.logits
        logit_error = (original_logits - new_logits).abs().max().item()
        value_error = (source.policy.predict_values(old) - model.policy.predict_values(new)).abs().max().item()
    if max(logit_error, value_error) > 1e-5:
        raise RuntimeError('Expansion changed original behavior before learning')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    model.save(args.output)
    restored = PPO.load(args.output, device='cpu')
    if restored.observation_space.shape != (48 * args.length,) or digest(args.source) != before:
        raise RuntimeError('Checkpoint roundtrip/source preservation failed')
    report = dict(source=str(args.source), source_sha256=before, output=str(args.output),
                  output_sha256=digest(args.output), history_length=args.length,
                  source_timesteps=source.num_timesteps, source_n_updates=source._n_updates,
                  max_initial_logit_error=logit_error, max_initial_value_error=value_error,
                  optimizer='Adam moments retained; older-frame columns initialized to zero',
                  limitation='Neutral expansion is not combat improvement; history must be learned')
    args.output.with_suffix('.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
