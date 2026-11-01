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
