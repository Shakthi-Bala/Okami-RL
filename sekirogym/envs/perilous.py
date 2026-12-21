"""Genichiro's perilous attacks (red 危 kanji, unblockable) and a reward for evading them.

The IDs were identified from evaluation video on December 18, 2026: 3022, 3025 and 3062 show
the perilous kanji. Together they caused about a third of the hits and half the damage the
Wolf took in real fights, and the policy almost never jumps or dodges (p < 0.003).
"""
PERILOUS_ATTACKS = (3022, 3025, 3062)
EVASIVE_ACTIONS = (4, 9)          # dodge, jump
# Response that counters each attack, measured with scripts/probe_perilous.py (Dec 19): 3025 is a
# blockable thrust that tracks evasions but is deflected by a guard press ~0.1-0.25 s before it lands.
COUNTER_RESPONSES = {3025: (2,), 3022: EVASIVE_ACTIONS, 3062: EVASIVE_ACTIONS}
# Attack lab (Dec 20, 422 trials): fast attacks 3065 (lands ~0.3 s) and 3071 (~0.25 s) are avoided by an
# early deflect or a backstep; 3007 by a jump (or a side-step). Guard and late deflects fail on all three.
LAB_RESPONSES = {**COUNTER_RESPONSES, 3065: (2, 4), 3071: (4,), 3007: (9, 4)}
# Attacks a dodge answers with a backstep; other dodges side-step (3025 and 3007 catch a backstep).
BACKSTEP_ATTACKS = (3065, 3071)
OBS_ONEHOT_OFFSET = 9             # hp/posture (4) + distance, dy, attacking (3) + timer, life (2)


def perilous_obs_indices(vocab):
    return [OBS_ONEHOT_OFFSET + vocab.index(a) for a in PERILOUS_ATTACKS]


class PerilousTracker:
    """Pays a bonus when a perilous attack started near the Wolf ends with no HP lost and its response used.

    `responses` maps each attack to the actions that count; the default is dodge or jump for all.
    """

    def __init__(self, bonus, near=6.0, responses=None):
        self.bonus, self.near = float(bonus), near
        self.responses = responses or {attack: EVASIVE_ACTIONS for attack in PERILOUS_ATTACKS}
        self.active = None
        self.stats = dict(seen=0, evaded=0, hit=0)

    def _finish(self):
        attack, self.active = self.active, None
        if attack is None or attack['distance'] > self.near:
            return 0.
        self.stats['seen'] += 1
        if attack['hit']:
            self.stats['hit'] += 1
            return 0.
        if attack['evaded']:
            self.stats['evaded'] += 1
            return self.bonus
        return 0.

    def update(self, action_id, took_hp, action, distance):
        reward = 0.
        if self.active and action_id != self.active['id']:
            self.active['hit'] |= took_hp > 0   # damage can land on the tick the animation ends
            reward += self._finish()
        if action_id in self.responses:
            if self.active is None:
                self.active = dict(id=action_id, distance=distance, hit=False, evaded=False)
            self.active['hit'] |= took_hp > 0
            self.active['evaded'] |= action in self.responses.get(action_id, EVASIVE_ACTIONS)
        return reward

    def reset(self):
        self.active = None
        self.stats = dict(seen=0, evaded=0, hit=0)
