# Genichiro: explicit grab input, exploration and a soft policy prior

The user explicitly confirmed a cutoff of **November 4, 8 AM Eastern** (13:00 UTC; epoch **1793797200**) after the initial request's "today" conflicted with the November 3, 11:09 PM Eastern clock. No live game work was started until that clarification arrived.

The previous history experiment collected 24,725 steps with 103 losses and no life breaks, then stopped around 7:59 AM after its second rejection. Tonight uses two preconfigured sequential experiments instead of treating that failed six-frame continuation as a stronger starting policy. The original October 24 checkpoint remains the preserved source: SHA-256 `361fc1dabb470efa44f65a2b4937a20baf43a23b2dfeb4ad158465c6c6eaec29`, 54,899 source steps, update counter 3960. It historically took one first life in three real attempts, with zero full wins.

## Completed preparation correction

The previous final evaluation failed before policy release because terminal separation dropped lock-on. Moving Wolf back while paused did not reacquire it. Preparation now resumes under the existing guardian, performs bounded lock reacquisition, pauses again and restores normal HP/posture without another position change. The guardian is then stopped and combat memory becomes read-only as before. Tests verify the protection/write boundary and that real combat can continue below the practice HP cutoff without memory writes.

A live original-policy check completed a recorded real fight with successful preparation reacquisition, ending in the normal phase-one story loss. Capture exited successfully and the checkpoint was restored. This validates that the earlier setup failure was repaired in this trial; it is not a combat improvement or proof that setup can never fail again. The recording is under `runs/genichiro_threat_20261104/lock_validation`.

## New learning configuration

- A **49th input** explicitly identifies tutorial Genichiro action 4100, observed in the synchronized grab/clinch damage clips. All original 48 input meanings and vocabulary entries remain intact. This is an observed active-grab indicator, not a verified advance warning or a perilous-move classifier. Broad legacy attack flags are unchanged.
- Actor and critic retain all original weights and Adam moments; the new input weight/moments start at zero. A 1.5 or 2.0 exploration temperature softens action probabilities while preserving the initial greedy action. On the historical trajectory, the source's mean dodge probability was approximately 0.58% and jump probability 0.12%; increasing exploration addresses their rarity without claiming that either action is always the right response.
- A **soft policy prior** retains all ten action probabilities on 423 training contexts from the historical successful first life. It does not sharpen the single chosen action as the earlier hard-action self-imitation did. Held-out trajectory blocks are excluded. No grab contexts occurred in this first-life prefix; the prior therefore supplies no grab expertise.
- After a PPO update, while the game is suspended or closed, an actor-only correction runs only if KL divergence on sampled prior contexts exceeds 0.03. It uses at most 16 updates at learning rate 0.000025, restores the PPO optimizer rate and logs before/after divergence and whether the target was met. The critic is not changed by this correction. This limits drift on the sampled recorded contexts; it is not a global policy guarantee and may not reach its target within the bounded updates.
- The existing evasion-spam penalty no longer penalizes repeated defensive attempts near the verified damaging 4100 grab/clinch just because it is outside the 3000-series attack flag. Other reward coefficients remain unchanged. No attack, dodge or jump is scripted during combat.

The seeds retain one-frame observations, with no six-frame history. Temperature 1.5 seed SHA-256 `57d1890236689bbf50b89ac9ac9254da6d612a006ea4fa842032b26d24446045`; temperature 2.0 seed SHA-256 `a5786988078c176dd2435f61df3113b28edc605d342f6c32abda9e23a0b9111b`. Their value estimates match the original exactly, and action distributions match the explicitly temperature-adjusted original within approximately 1.2e-7. Seeds and priors have companion hash/lineage reports under `runs/genichiro_threat_20261104`.

## Pilot and staged supervision

A recorded pilot compares two sampled practice attempts for each of the original, temperature 1.5 seed and temperature 2.0 seed. Sampling uses explicit seeds; it does not make game physics deterministic. Timestamped telemetry and full silent clips are retained. The pilot is pending at this initial document snapshot; no improved performance is claimed.

`scripts/run_genichiro_plan.py` schedules stage one (`ppo_genichiro_threat_v17`) for at most three hours including evaluation. Stage two (`ppo_genichiro_threat_v18`) uses the remaining authorized window, with 45 minutes reserved before 8 AM for final evaluation/restoration. A rejected or time-bounded first block moves to the second preset. If stage one preserves a simulated-life champion, stage two continues that exact policy and matching prior; otherwise it uses its separate stronger-exploration seed. This is an explicit two-stage plan, not an automated invention of new algorithms. Both stages can still end early if they fail their progress checks.

Only one game controller runs at a time. The outer plan checks process inventory, requires the prior controller to exit, and restores the verified save between stages. Wall-clock and monotonic elapsed limits both bound the global session. Each supervisor retains 25-minute workers, two-attempt candidate/seed frozen comparisons, rejection archives, bounded rollback/learning-rate adaptation, and alternating original/candidate real evaluation. Early rejection is now reported as `early_stopped`, with its reason, instead of the misleading `budget_complete` label.

PPO settings: learning rate 0.0000125, entropy 0.01, gamma 0.995, 256-step rollouts, target KL 0.03, engagement reward, 90-second maximum one-life practice, 35% remaining-player-HP loss cutoff, normal maximum HP, and native optimizer suspension. The practice cutoff and simulated life refills still differ from actual low-HP two-deathblow combat. That remains a task limitation; the current changes do not claim to solve it.

Optional training media use 1280x720 at 24 fps and system-loopback audio, never microphone audio. Important results and samples go to the previously authorized Discord webhook. Changes/results are committed and ordinarily pushed without force pushes. Secrets, personal saves, model archives and INFO.md remain ignored. Both actual deathblows require video review before any full-win claim.

**99 offline tests passed**, including actual PPO/prior-hook execution, source/value preservation, policy roundtrip with exploration temperature, actor-only drift reduction, grab encoding/reward behavior, global stage deadlines and existing save/input/read-only-evaluation checks. Live pilot/training evidence will be appended before claiming the learner is running.

## Protected reset pause change

The pilot exposed repeated menu waits and file reloads between short practice fights. For practice controllers explicitly selecting native process pause, completed episodes now suspend the verified game process immediately. Reset can retain that suspension while restoring normal stats/positions under guardian protection, then resume and prove actual menu, movement and lock-on responses. New sessions still require the original playable-menu check. Real-fight evaluation retains its separate protected preparation and read-only combat boundary.

The guardian skips monitoring/writes during native suspension; preparation writes are explicit and occur only outside policy combat. A preparation-pause helper refuses unprotected calls. Logs distinguish optimizer, preparation and terminal suspensions, so their totals cannot be presented as optimizer-update counts. Three additional tests cover protected-only suspension, retaining an existing pause and resume-before-menu-check ordering. **102 tests passed** with this reset change before live validation. No throughput improvement is claimed until the new learner has actually performed resets.

## Completed sampled pilot

All six trials completed and the verified pre-fight save was restored. All were losses, with zero simulated lives. Original-policy boss HP damage was **20%/10%**, temperature 1.5 **10%/15%**, and temperature 2.0 **20%/15%**. Peak posture pressure was respectively 36.7%/17.9%, 34.8%/18.9%, and 29.4%/19.5%. These tiny sequential samples do not establish an improvement or justify declaring the highest sample mean a better policy.

The original sampled zero dodges/jumps in both trials. Temperature 1.5 sampled two dodges in each trial and one jump in its second; temperature 2.0 sampled seven/four dodges and one jump in its second. This verifies that exploration reaches actions which were rare in the source; it does not validate their timing or effectiveness. The source value/distribution preservation checks and all initial player HP values remain independently reviewable from the retained data.

Code and preparation fixes were pushed as `9cdad59`; protected reset pausing was pushed as `e41d9f2`. The staged plan is launched only after the pilot process exited and its `completed`/`checkpoint_restored` flags were verified. Actual learner updates remain pending at this document snapshot.

## First live reset correction

The first native preparation suspension exposed a startup bug: resume tried to shift action-age trackers before the first reset had created them. That worker collected zero steps. Resume now checks whether episode clocks exist, with a regression test specifically covering the first reset. **103 tests pass** after this correction. The existing supervisor remains in place; only the identified zero-step replacement learner was terminated so its next worker could load the correction. The original checkpoint and zero-step continuation were verified before replacement. No PPO progress or improvement is credited to the failed startup attempts, and neither deadline was extended.

## Actual PPO and reset progress confirmed

By approximately **11:41 PM Eastern**, the corrected learner had saved completed PPO updates at **256 and 512 new steps**, with successful native optimizer resumes (approximately 0.168/0.184 seconds). Soft-prior checks ran after both updates and reported sampled KL approximately 0.0000013/0.000143, below the 0.03 target; therefore no auxiliary correction steps were needed yet. These checks are execution evidence, not evidence of fighting improvement.

Native preparation/terminal reset pauses also resumed successfully in live Sekiro. An early reset still failed its movement probe and correctly rebuilt the encounter from the save. Inspection showed that immediately freezing after a hit can retain its stagger into the next preparation probe. A tested follow-up retains the existing 1.2-second protected separation/recovery interval before terminal suspension. **104 tests pass** after adding its protected-ordering regression. The active worker retains its already loaded immediate-pause implementation; the recovery interval loads in its next scheduled worker. It is not claimed as live-validated at this snapshot. Native reset changes are not presented as a controlled throughput improvement.

The outer plan PID at launch was 46728; first supervisor PID 55196, session `20261104_043139` (verify fresh inventory). Stage one ends no later than approximately 2:31 AM Eastern, with collection ending 30 minutes earlier. The global deadline remains 8 AM; stage two reserves its final 45 minutes for evaluation/restoration. Source, learned candidates and prior data remain separately preserved. No new life success or full victory is claimed.

## Startup checkpoint and media verification

At the 11:48 PM snapshot, the learner had saved **2048 steps and eight completed PPO records**, update counter 4040, with nine completed practice losses and zero life breaks. A hash-checked snapshot is preserved separately at SHA-256 `437774534173d665cdc62c1fc39a8b0fd425b37af6fbbb61679d818199c0ea6d`; `live_confirmed.json` records the exact snapshot and original source hash. The current learner may advance beyond it. The soft-prior divergence remained below its target, so these records show checks rather than executed auxiliary correction steps. No frozen trained-policy comparison has completed at this startup snapshot.

The initial automatic sample request produced no MP4/GIF after display-transition capture errors. Recording now refreshes its screen worker in a background thread once gameplay starts, retries after empty results, and makes bounded early sample retries when no first MP4 exists. This does not block the policy control loop. Those automatic changes load in the next scheduled learner; the active worker remains on its loaded version.

An independent read-only sample, captured while PPO continued, exercised the new recorder restart and delivered **one MP4/GIF pair** to Discord. This was a separate local capture helper, not a successful automatic episode-three upload. MP4 verification: H264 1280x720 at 24 fps, eight seconds, AAC 48 kHz stereo loopback. PCM samples were nonzero but very quiet (RMS approximately -74 dBFS); no claim of loud/clear game audio is made. The capture helper exited and the sample is under `runs/genichiro_threat_20261104/startup_sample`.

The earlier zero-step worker's exceptional game cleanup also left its audio helper alive. Its parent/process command were independently verified, its existing stop-file mechanism was signaled, and process exit was confirmed. The active learner's recorder was left running. Training cleanup now nests save/game/recorder finalization so screen/audio capture closes even if saving or game cleanup raises; a regression test exercises that error path. This correction also loads in subsequent workers.

The final regression suite passed **105 tests**. Automatic missing-first-clip retries are bounded to three per worker, allowing a fresh later worker to produce the initial sample even after the run's global episode count passes six. An independent sample has already been delivered; ongoing automatic delivery still requires checking subsequent logs/files.
