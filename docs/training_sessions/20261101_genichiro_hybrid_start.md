# Genichiro: recorded defensive diagnostics and an explicitly assisted hybrid

Afternoon authorization: November 1 until **4:30 PM Eastern** (21:30 UTC, epoch **1793568600**). Approximately 100 minutes were available at the request. This window prioritizes a recorded defensive experiment, a bounded PPO block, and final real evaluation/restoration; it does not establish a trained visual perception model or complete the longer research plan.

The original October 24 source policy remains unchanged at SHA-256 `361fc1dabb470efa44f65a2b4937a20baf43a23b2dfeb4ad158465c6c6eaec29`. Separate hybrid seeds retain its learned weights and mark scripted assistance in checkpoint metadata. A hybrid result must never be presented as a pure learned-policy win.

## Controller and instrumentation

The first hybrid replaced idle with held guard when locked onto a living attacking boss within five units. It preserved all other requested actions. Per-tick JSONL records pre/post memory state, requested action, executed action, override status, wall/monotonic timestamps and button-submission timestamps. These timestamps describe API submissions, not proof of game acceptance. Full 30 fps diagnostic clips have per-frame wall-clock timestamp arrays for alignment.

The button scheduler also had a reproducible stale-callback race: an old canceled release callback could release a newer tap/hold. Releases now verify that their timer is still current. The regression test reproduces that concurrency ordering without driving the game. Whether this race contributed materially to prior losses has not been established.

Practice now allows boss HP to reach depletion (HP <= 1), marking a **simulated life break** and refilling under the existing guardian, just as for a posture break. The old 15%-boss-HP safety cutoff no longer discards that progress. This still does not practice a real deathblow. During final real evaluation, hybrid checkpoints explicitly enable scripted approach/attack during a broken-posture deathblow window, along with their guard rule; original-policy attempts retain their own unassisted metadata. Combat memory remains read-only.

## First diagnostic pilot

`runs/genichiro_hybrid_20261101/pilot/benchmark.json` completed with save restoration, two original then two idle-assisted practice fights. All used a 35% player-HP cutoff and 60-second maximum. All four were losses.

| Controller | Boss HP damage | Peak posture pressure | Diagnostic guard events |
| --- | --- | --- | --- |
| Original | 20.0%, 15.0% | 28.6%, 42.9% | 0, 0 |
| Idle-to-guard | 0%, 20.0% | 17.3%, 27.1% | 4, 0 |

The idle-only assistance did not improve aggregate progress in this small pilot. Its first trial contained 42 overrides and four damage-free guard-block candidates during move 3092, with synchronized frames showing sword-contact effects. These are not certified perfect deflections. The second assisted trial had only two overrides.

All five assisted-trial HP-damage events occurred during a requested deflect tap or forward movement (384 and 144 HP damage respectively, summed across both trials). This motivated a second controller, `threat`: near an attacking boss it substitutes guard for idle, deflect taps and forward movement. It preserves attack, dodge, jump, backward movement and lateral movement. Guard is not assumed to defeat every attack; perilous moves and posture breaks remain risks. The revised seed and both prior checkpoints are retained separately, and a second recorded pilot runs before selecting the training block.

The trace analyzer groups episodes before checking guard events, avoiding false evidence across HP refills. It produces a JSON summary and frame contact sheet, `guard_event_review.jpg`, for human review. This is diagnostic computer vision/video processing, not a validated automatic parry/perilous detector feeding the policy.

Offline validation: **84 tests passed**, including guard mapping, preservation of active choices, checkpoint assistance metadata, stale timer release, episode-boundary event isolation, the HP-depletion practice route and existing save/read-only-combat checks. No new victory or reliable combat improvement is claimed. The selected training configuration and actual progress will be appended after the revised pilot.

## Revised pilot and selected training block

The `threat_pilot` completed with checkpoint restoration. Two assisted practice attempts dealt **35.0% and 15.0% boss HP damage**, with peak posture pressure **36.8% and 17.9%**. Both were losses, in approximately 20.1 and 16.6 seconds. The telemetry criterion found six and two damage-free guard-block candidates, respectively, with 92 and 78 overrides. This supports testing the new control mapping; two sequential trials do not establish a reliable improvement. No perfect-deflect claim is made. Initial player HP was checked as 320 in all six pilot trials.

Selected seed: `runs/genichiro_hybrid_20261101/threat_seed.zip`, SHA-256 `955eb910580eb50ba4d744b4c4ba8783b8e3fa1393f168c9fe26e426f8170816`. It retains the original learned weights, adding explicit assistance metadata. Source counters are 54,899 collected steps / 3960 PPO updates. Revised pilot JSON SHA-256: `9d1ee46e9ea9f24e13e36bd89da4c6b912e447c519e90823191dc5307eb5dea4`.

Run `ppo_genichiro_hybrid_v15` launched at approximately **3:08:48 PM Eastern**, supervisor PID 29056 (verify live inventory). The seed and dated archive were hash checked; no previous controllers remained. Settings: guard-support mode `threat`, learning rate 0.00005, entropy 0.01, gamma 0.995, 256-step rollouts, target KL 0.03, 90-second simulated one-life practice, 35% remaining-player-HP loss cutoff and engagement reward. There is no imitation replay in this block. The main reward coefficients remain unchanged to test the controller change; the HP-depletion completion route is now admitted. Both proposed and executed actions are logged; PPO learns under this action mapping, so defense assistance must remain enabled during its evaluation.

Twenty-minute workers and bounded engagement/plateau checks remain enabled. Training ends by **4:00 PM Eastern** (epoch 1793566800), with a 30-minute real-evaluation reserve. This experiment explicitly evaluates `latest.zip` against the original source rather than silently substituting the initial hybrid seed. Earlier and tested snapshots remain separately preserved. Policies report their guard assistance mode and deathblow assistance; the hybrid's scripted deathblow rule covers HP depletion as well as posture breaks. This is an assisted comparison, not a pure-policy benchmark.

After adding explicit final-candidate selection and its regression test, **85 offline tests passed**. Source instrumentation was committed/pushed as `88c9845`; later configuration/evidence will be committed separately. Actual new PPO progress is pending launch verification. Full diagnostic clips have timestamps; no trained visual state detector or recurrent policy is claimed in this bounded block.

## Live optimization and preparation overhead

The hybrid learner acquired combat and saved actual PPO updates at 256 and 512 new steps (update counter 3970 and 3980). Subsequent updates continued, but a mid-rollout menu failure still forced checkpoint recovery. New traces showed continued substantial preparation costs, so optimization pausing is being separated from menu-based reset checks.

An optional native process pause holds a handle to the verified `sekiro.exe` process, suspends it only for optimizer work and resumes before further control/reset/close. The guardian skips memory monitoring/writes during that pause; observation-age clocks and episode wall duration exclude the suspension. The helper refuses an unexpected executable and keeps the same handle across suspend/resume, avoiding PID-reuse targeting. Existing supervisor termination/verified restore remains the crash-recovery path. It uses the native API signatures also present in [psutil's Windows declarations](https://github.com/giampaolo/psutil/blob/master/psutil/arch/windows/ntextapi.h); no security settings or other apps are changed.

The mechanism was tested against an agent-created heartbeat child: writes stopped during suspension and resumed afterward; the default game-only name check rejected that Python process. Environment tests checked guardian state and clocks. **88 tests passed** after adding this coverage. The hybrid learner's next worker defaults to process pausing; non-hybrid defaults remain menu-based, and the choice is recorded in `controller_contract.json`. Reset checks still use verified actual menus. The active earlier worker retains its loaded menu implementation until replacement. Real-game pause/resume validation and any throughput benefit remain pending; successful helper tests are not combat evidence.

At 3:24 PM the identified earlier learner was replaced during a verified setup/recovery period after a valid **2304-step** PPO checkpoint was saved. The existing supervisor performed its frozen comparison and started worker two. The comparison had zero life successes; its updated hybrid dealt 10%/20% HP damage versus the hybrid seed's 10%/5%, a small provisional sample rather than proof of progress.

**Live process-pause verification at approximately 3:32 PM:** worker two's contract reports `optimizer_pause: process`. Its logs show game suspension, a completed PPO update saved at **2560 steps**, and successful resume after **0.164 seconds**; policy interaction then continued. This establishes that the new pause path runs in Sekiro, not just the helper test. It does not establish aggregate throughput improvement, perfect state equivalence after game resumption, or better combat. Remaining reset/menu recoveries still require monitoring.

Diagnostic episodes now receive unique IDs across worker reloads. The analyzer also separates legacy traces on episode/tick resets so reused numeric episode counters cannot merge into false block evidence. With that additional regression coverage, **89 tests pass**. The recorded-contact timing observations remain exploratory data; they are not treated as a validated parry timing table or fed into the controller. No further architecture/reward changes are being inferred from them during this block.
