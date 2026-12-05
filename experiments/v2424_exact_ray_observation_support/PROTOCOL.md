# Causal first-sample constraints on the actual A observations

Use the unchanged declared single circular actor and reliable noisy lidar
ranges, original bounded noise and quantized ray samples. On each selected
history frame, cover the tracked position rectangle with 0.02 m tiles.
Remove a tile only if a compatible unknown hit is impossible throughout
the tile, or an earlier incompatible hit is certain throughout it.
Use the prior map to reproduce known hits. A dropped or saturated return
supplies no new constraint. A degenerate calculation falls back to the
unchanged measured hull. Actor truth, clean ranges and future observations
are excluded from inference.

Apply the resulting y intervals to the unchanged periodic interval-box
forecast. Compare the same 32 frozen vehicle predictions from V2423 at
both measured viewpoints. Audit the raw ray geometry independently from
recorded clean-range bytes and evaluate actor coverage at every selected
frame and through every queried complete 2,200-step stop. Keep all
thresholds, paths, no-change baseline and outcome labels. This analytical
wave gives no vehicle authority. CPU2 original dual-lock isolation at most
360 seconds. CPU5 verifies exact archives and temporary-copy clearance.
Zero vehicle and formal steps, Stage, hardware or training.
