# One-hour Genichiro training extension

The user authorized another training hour at approximately 1 PM Eastern on October 27, 2026. The earlier seven-hour session had already completed evaluation, closed the game, and restored the save. The extension is a separate run, `runs/ppo_genichiro_engagement_extension_v11`, with a hard cutoff of **2 PM Eastern**, epoch `1793124000`.

Continue the exact final v10 checkpoint: SHA-256 `a9a0a98d27ae3b2992dbf70667a0e8aa8c2c4aea56035e8979a8e6f27c78eeac`, 40,489 source steps and optimizer update count 5390. The copied `initial_policy.zip` and a dated parent archive were hash-verified. The extension's collection counter is separate; the learned weights and optimizer are loaded. Original parent, candidates, and the v10 simulated-life milestone remain unchanged.

Keep the adapted learning rate 0.000025, entropy 0.02, gamma 0.995, 256-step rollouts, and `engagement` reward. Use fifteen-minute worker blocks with two deterministic practice checks when enough new steps and time remain. Preserve rejected candidates before rollback and stop after repeated failures. Normal player max HP, 35% practice loss cutoff, and 60-second episode limit remain in effect.

Reuse today's passed, hashed control validation with five and two measured guard blocks; every environment reset still verifies actual menu state, movement and lock-on. The previous controller was confirmed absent before launch. Supervisor session `20261027_170158` started at 13:01:58 Eastern. PID at launch 14648; verify current processes before any later controller action.

The preceding session recorded one simulated first-life practice break, but its final candidate recorded no first-life transitions in two real evaluation attempts. The milestone is not a verified real victory. Four real evaluation fights just completed, so this extension allocates its remaining window to training and deterministic practice checks rather than repeating that full evaluation. No new combat improvement is claimed at startup.

Automatic checkpoint archives, final save restoration, local result commits and authorized Discord updates remain enabled. No source behavior changed for this extension, and there is no Git push.
