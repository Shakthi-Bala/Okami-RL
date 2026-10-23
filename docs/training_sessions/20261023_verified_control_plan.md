# October 23 verified-control session

The current clock was checked against UTC: 08:31 UTC is 04:31 Eastern, giving
approximately six and a half hours until the user's 11:00 Eastern cutoff today.
The earlier host reading of 08:19 Eastern is inconsistent with this current
verified clock and must not be used for the session deadline. The fixed deadline
is 2026-10-23 15:00 UTC, epoch 1792767600.

Run: `ppo_genichiro_verified_v6`. The outer session starts with control validation
and only launches PPO if actual control effects pass. It makes at most two
bounded validation attempts. Local Git reports and Discord clips are enabled.

The previous Start-button bookkeeping is replaced by an isolated automatic
game-window menu monitor. Three small reference patches match across equipment
and inventory tabs. Held-out recorded menu/combat frames test classification.
Stale, ambiguous or unavailable capture blocks transitions. Display-mode capture
failures may restart the isolated monitor, with a bounded recovery rate.

Menu changes use explicit button press/release and fresh visual confirmation.
Every reset also requires opposite stick inputs to produce opposite measured
displacement under preparation protection. The probe is outside the learned
episode; position and stats are restored afterwards. Unexpected menus or lost
foreground during policy steps abort the transition. Real evaluation uses the
same active-game check and cannot count a paused attempt as survival.

The live gate requires three verified menu pause/resume cycles, movement proofs,
measured boss HP damage from attack inputs, and beneficial defensive posture
events on at least two separate deflect-only trials. Scripted diagnostics are
explicitly labeled. Posture events without player HP loss show defensive effect;
they do not by themselves prove perfectly timed deflections. No boss win is
inferred from this gate.

After a pass, PPO starts from the earlier v4 step-5,000 checkpoint, one simulated
life, net-posture rewards, 60-second episodes and the same conservative hourly
frozen comparisons. The last 25 minutes are reserved for recorded real-fight
evaluation. If validation fails, PPO does not launch. The immutable pre-fight
save is restored with Sekiro closed at cleanup. No push is performed.

All 37 offline regression checks passed before launching live validation. Live
results remain under the ignored run folder and must be checked before claiming
that policy optimization has started or combat has improved.
