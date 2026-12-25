"""Boss life-transition evidence from a real fight. Full wins still need video review."""
from dataclasses import dataclass


@dataclass
class TwoLifeEvidence:
    phase: int = 1
    first_depleted_at: float | None = None
    first_transition_at: float | None = None
    final_zero_at: float | None = None
    # The real final deathblow leaves the boss at 1 HP, not 0; flag it for review.
    final_depleted_at: float | None = None

    def observe(self, boss, now):
        if boss is None:
            self.final_zero_at = None
            return  # Losing an actor is not evidence of a kill.
        if self.phase == 1:
            if boss.hp <= 1:
                self.first_depleted_at = now
            elif (self.first_depleted_at is not None
                  and 0 < now-self.first_depleted_at <= 20
                  and boss.hp >= .9*boss.hp_max
                  and boss.posture >= .5*boss.posture_max):
                self.phase = 2
                self.first_transition_at = now
            return
        if boss.hp <= 1 and self.final_depleted_at is None:
            self.final_depleted_at = now
        if boss.hp == 0:
            if self.final_zero_at is None:
                self.final_zero_at = now
        else:
            self.final_zero_at = None

    def victory_candidate(self, now):
        return self.final_zero_at is not None and now-self.final_zero_at >= .5
