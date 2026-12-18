# Genichiro session — December 18, 2026 (train for the real fight)

Budget: until 2 PM Eastern (19:00 UTC). This session carries out the plan written at the end of
[December 17](20261217_genichiro_long_sampled.md): change the practice setup before training again.

## Analysis before any change

From the December 16–17 real-fight recordings (89 fights, 360 hits on the Wolf):

- **Hit sizes:** max 192 HP, 95th percentile 144 (Wolf max 320). The Wolf dies after about 4 hits.
- **Second-life entries:** the Wolf's HP when Genichiro rose for life 2 was 256, 96, 16 and 160.
- **Perilous attacks:** video frames at the start of the most damaging attacks show the red 危
  kanji on **3025, 3022 and 3062**; 3065, 3006 and 3068 are normal (deflect sparks). The three
  perilous attacks caused 122 of the 360 hits and, at 80–123 HP per hit, about half of all damage.
- **The policy can't answer them:** at perilous-attack states, `v23_final.zip` picks jump with
  p ≈ 0.0003 and dodge with p ≈ 0.002 (jump logit 7.4 below the top action). A reward alone would
  practically never be discovered.
- **Practice deaths:** 0 deaths and 0 story exits in 733 practice losses at the 35% threshold
  (the guardian refills within 5 ms), so a much lower threshold is safe to try.

## Changes (commit e084350, 9 new tests, 130 pass)

1. **Train for the real fight:** practice losses at 5% Wolf HP (`--loss-hp-fraction .05`) instead
   of 35%, so episodes cover the whole HP bar.
2. **Practice the second life:** `--life2-start-fraction .5` with `--practice-lives 2`. Half of the
   resets count Genichiro's first life as taken and set the Wolf to a random 25–80% HP; the other
   half are full two-life episodes. A practice win needs the remaining life(s).
3. **Perilous attacks:**
   - `--perilous-bonus .3`: reward when a perilous attack that started within 6 m ends with no HP
     lost and a dodge or jump used (`sekirogym/envs/perilous.py`).
   - `--perilous-explore`: `PerilousExplorationPolicy` adds +4.5 to the jump logit and +3.5 to the
     dodge logit only while a perilous attack ID is observed. It adds no parameters, so `v23_final`
     loads unchanged; on real-fight perilous states its jump/dodge probabilities rise to 4.5% / 5.2%.
     The bias is part of the policy (PPO log-probabilities stay consistent) and the network can
     learn to cancel it.

## v26

`ppo_genichiro_realfight_v26`, from `runs/genichiro_20261217/v23_final.zip`, sampled policy,
entropy 0.02, learning rate 1.25e-5, 180 s episodes, 90 s engagement checks, no plateau gate.
Training 09:30–17:20 UTC, then a sampled real comparison against `v23_final.zip`: two batches of
5 + 5 alternating fights (seeds 20261181, 20261182), finishing before 19:00 UTC. Judged on real
fights only. Pre-fight save verified before start (`d6f2a39f…`).

First episode: ran to the 5% threshold with no death or story exit; 3 jumps and 6 dodges in 215
steps (v23 in real fights: 0.0% jump, 0.3% dodge).

## Progress

### First 87 episodes: evasions made perilous attack 3025 worse

Perilous attacks near the Wolf (6 m): 76 seen, 16 evaded unhurt, 38 hit (50%); over the last 25
episodes 57% hit with fewer evasions, so the policy was learning to cancel the exploration bias.
For comparison, `v23_final` in real fights: 53 seen, 0 evaded, 24 hit (45%). No practice wins, no
deaths or story exits at the 5% threshold.

A per-tick trace (enabled for perilous runs, commit d461325) showed why. Against 3025, the Wolf
was hit in **8 of 9** cases when he jumped or dodged and in 0 of 5 when he did not. The `dodge`
action pressed dodge with a neutral stick, which is a **backstep** while locked on; a lunging
perilous thrust follows a backstep. In real fights (104 instances of 3025 near the Wolf), no
normal action changed the 53% hit rate, and 3022 starts at point-blank range (1.7 m) and hits 73%.

**Fix (commit 6c86569):** `--side-dodge` makes dodge hold the stick sideways before the press (a
side-step). Saved on the model as `sekiro_side_dodge` and applied by the benchmark and the
real-fight evaluator, so evaluation uses the same controls. The supervisor was stopped cleanly
at 11:38 UTC (save restored, `d6f2a39f…`) and relaunched in the same run folder from `latest.zip`
(24,164 steps, episode 87) with `--side-dodge`; deadlines unchanged.

### Side-dodge: evasions only work at the start of the attack

First ~25 side-dodge episodes: perilous attacks near the Wolf hit 44% (14/32) against 49% before.
Per-tick trace, by first evasion time (hits / tries): 3022 side-dodge in the first 0.5 s 0/3, no
evasion 3/5; 3025 jump or dodge in the first 0.3 s 1/5, later 9/9, none 3/9; 3062 hit almost
regardless (n = 9). Late evasions get hit, which teaches the policy to cancel the bias.

**Change (commit 7e6471d):** `PerilousExplorationPolicy` raises dodge/jump only while the attack is
in its first 0.3 s (observation 7, time since the boss action started, ≤ 0.15). Takes effect at
the next 25-minute trainer restart.

### Early-only window was too early; per-attack window before the hit

The early-only bias first looked better (9 instances, 22% hit), but over 73 instances the hit rate
returned to 39–46%. The trace showed why: each perilous attack lands at a fixed time. 3025 (51 of
the 73) hits at tick 6 (0.6 s); side-dodges at ticks 1–3 were hit 13/21 and early jumps 3/3,
because the evasion ended before the blade arrived. 3022 hits at 0.7–0.8 s and 3062 at 0.9 s.

**Change (commit after 96ff756):** the exploration bias now applies per attack in the 0.3 s before
its typical hit: 3025 0.3–0.5 s, 3022 0.4–0.6 s, 3062 0.6–0.8 s. Takes effect at the next
trainer restart (about 08:55 Eastern).

### 3025 tracks every evasion; deflect is its best answer

Per-attack windows, first 61 perilous attacks near the Wolf: 13 evaded, 24 hit (39%). Evasions now
work against 3022 (0 of 6 hit, against 2 of 5 without) but not against 3025: side-dodges and jumps
at every tick from 0.1 to 0.5 s were hit 13 of 17 times. The side-dodge does move the Wolf about
1.5 m sideways in 0.5 s (a jump moves him 0.7 m back), so the attack tracks the step. Over all
traces (v15–v18, v26; 538 cases of 3025 within 6 m), by the last fresh deflect press before the hit:

| Last deflect press | Cases | Hit |
|---|---:|---:|
| 0.2 s | 33 | 58% |
| 0.3 s | 58 | 62% |
| 0.4 s | 89 | 67% |
| 0.5 s | 136 | 62% |
| 0.6 s | 131 | 66% |
| no deflect press | 59 | 76% |
| dodge or jump at 0.4–0.6 s | 12 | 100% |

About 30% of deflect presses cost posture but no HP, so the attack is blockable (a thrust, not
a sweep), but the Wolf has no Mikiri Counter in this fight. At 10 decisions per second no action
here beats 3025 reliably.

**Change:** 3025 is removed from the exploration windows (the bias pushed it toward its worst
option). 3022 and 3062 keep theirs. Takes effect at the next trainer restart (about 10:35 Eastern).

## End of training

v26 stopped at the 12:20 deadline (17:20 UTC) after **96,443 steps and 346 practice episodes**,
with **0 practice wins**, no deaths and no story exits at the 5% loss threshold. The supervisor
restored the pre-fight save (`d6f2a39f…`). `v26_final.zip` = final `latest.zip` (sha256 `7d786bac…`).

**Evaluator fix (commit f3697a7):** the second-life HP check ran even with second-life starts off,
so `evaluate_tutorial_fight.py` raised `ValueError` in the env constructor. That crash had already
emptied an earlier 06:38 eval (moved to `runs/genichiro_20261218/stale_0638/`). Fixed a minute
before today's eval started.

## Real fights: v23_final against v26_final

20 sampled real fights, alternating, two batches of 10 (seeds 20261181 and 20261182); output in
`runs/genichiro_20261218/v26_real_eval_b{1,2}`. Save restored after both batches.

| Policy | Fights | First deathblows | Mean boss damage | Best | Damage per fight |
|---|---:|---:|---:|---:|---|
| `v23_final` | 10 | 0 | 21.0% | 46.3% | 10, 24, 25, 15, 10, 30, 46, 15, 20, 15 |
| `v26_final` | 10 | 0 | 26.0% | 40.1% | 25, 25, 25, 30, 40, 20, 25, 20, 35, 15 |

Every fight was lost in life 1 (the evaluator labels each as `story_exit_requires_review`; each one
ended at 1 HP), so there was no deathblow to check on video. Perilous attacks within 6 m:
v23_final 20 seen, 9 hit (45%); v26_final 19 seen, 10 hit (53%; 3022 1 of 3, 3025 8 of 14).

**Verdict:** v26 is not better than v23_final in real fights. Its 26.0% mean is within the range of
v23_final's earlier 30 fights (26.7%), and its perilous hit rate did not drop. The best policy is
still `v23_final` (3 first deathblows in 40 real fights so far).

## What the plan delivered and what is left

1. **Full-HP practice (done):** practice ran to 5% Wolf HP for 346 episodes with no deaths.
2. **Second-life practice (done):** half of the episodes started in life 2 at 25–80% Wolf HP.
3. **Unavoidable hits (diagnosed, not fixed):** the top perilous attacks are 3025, 3022 and 3062.
   3022 can be side-dodged. 3025 (≈70% of perilous attacks) is a thrust that tracks side-dodges,
   jumps and backsteps; deflect is the best available action and still gets hit about 62% of the time.
4. **10+ real fights (done):** 10 per policy, no improvement.

**Next session:** the limit against 3025 is timing at 10 decisions per second, not the reward.
Options, in order of cost: (a) train deflect timing against 3025 specifically (a reward for a
deflect with no HP loss during 3025); (b) run the controller at 20 Hz so a deflect can land inside
the parry window; (c) a dodge toward the left as well as the right, to test whether 3025 tracks
both sides.
