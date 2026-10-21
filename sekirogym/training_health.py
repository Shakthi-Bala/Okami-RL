"""Small, dependency-free records for training diagnostics and practice milestones."""
import math


def optimization_record(values, timesteps):
    record = {'timesteps': int(timesteps)}
    for key in ('approx_kl', 'clip_fraction', 'entropy_loss', 'explained_variance',
                'policy_gradient_loss', 'value_loss', 'learning_rate', 'n_updates'):
        value = values.get('train/' + key)
        if value is not None:
            number = float(value)
            if math.isfinite(number):
                record[key] = number
    return record


def practice_milestone(info, previous_lives, configured_lives):
    """Return new simulated-life evidence, never infer it from return or survival."""
    lives = info.get('lives_taken', 0)
    if (info.get('practice_only') is not True or 'result' not in info
            or not isinstance(lives, int) or isinstance(lives, bool)
            or not previous_lives < lives <= configured_lives):
        return None
    return {key: info[key] for key in ('episode', 'result', 'lives_taken',
                                      'ep_steps', 'ep_return') if key in info}
