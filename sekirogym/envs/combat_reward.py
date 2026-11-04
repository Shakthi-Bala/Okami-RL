"""Genichiro reward based on measured combat progress, not button presses."""
import math


def combat_reward(previous_player, previous_boss, player, boss, action, evasion_run,
                  *, mode='legacy', state_refilled=False):
    if mode not in ('legacy','net-posture','engagement'):raise ValueError('Unknown combat reward mode')
    components=dict(
        dealt_post=max(0,previous_boss.posture-boss.posture)/boss.posture_max,
        dealt_hp=max(0,previous_boss.hp-boss.hp)/boss.hp_max,
        took_hp=max(0,previous_player.hp-player.hp)/player.hp_max,
        took_post=max(0,previous_player.posture-player.posture)/player.posture_max)
    regenerated=max(0,boss.posture-previous_boss.posture)/boss.posture_max
    # A guardian refill is an episode/life boundary, not Genichiro recovering
    # naturally during combat. Never charge it as failed pressure.
    components['posture_recovery_cost']=(6*regenerated if mode in ('net-posture','engagement') and not state_refilled else 0.)
    distance=math.hypot(player.x-boss.x,player.z-boss.z)
    components['distance']=distance
    components['disengagement_cost']=.015*min(1,max(0,(distance-4)/8))
    if mode=='engagement':
        components['disengagement_cost']=.08*min(1,max(0,(distance-4)/4))
    # Recorded tutorial grab/clinch 4100 is outside the broad 3000-series flag.
    # Avoid discouraging defensive attempts during this verified damaging move.
    threat=boss.attacking or (boss.hp_max==1598 and boss.action_id%100_000_000==4100)
    components['evasion_spam_cost']=(.015 if action in (4,9) and evasion_run>=3
                                    and not (threat and distance<5) else 0.)
    # A deflection can raise Wolf's posture without costing HP. Penalizing that
    # increment against the boss's much larger posture pool discouraged defense.
    components['posture_break_cost']=.5 if previous_player.posture>0 and player.posture<=0 else 0.
    reward=(6*components['dealt_post']+8*components['dealt_hp']-4*components['took_hp']
            -components['posture_break_cost']-components['disengagement_cost']
            -components['evasion_spam_cost']-components['posture_recovery_cost']-.002)
    return reward,components


def disengagement_steps(previous, distance, mode):
    """Count combat ticks, excluding menu/optimization time and brief retreats."""
    return previous+1 if mode=='engagement' and distance>8 else 0
