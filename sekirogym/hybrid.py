"""Scripted guard assistance for the hybrid baseline (not learned defense)."""
import math


def guard_idle_action(requested, state, mode='idle'):
    """Apply the selected fallback; preserve attack, dodge, jump and retreat."""
    me,boss,locked,*_=state
    supported=(0,2,5) if mode=='threat' else (0,)
    if (int(requested) in supported and me and boss and not me.dead and not boss.dead
            and locked and boss.attacking
            and math.hypot(me.x-boss.x,me.z-boss.z)<=5):
        return 3
    return int(requested)
