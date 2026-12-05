# RPP brake and reobserve diagnostic

One exposed common_02 task, unchanged registered v3 RPP solver, public
route, costmap, sensor noise, physical thresholds and five-step cadence.
V2283's predicted-collision refusal is a fixed development observation.
The V2284 map-only and raw-range controls never enter online decisions.

On either of the two explicit RPP predicted-collision refusals, discard the
response and apply only the existing zero-motion servo command. Continue
braking at each dispatch boundary until actual planar speed is at most the
existing 0.005 m/s actuation threshold. At the next boundary, reconstruct
the poisoned RPP handle and obtain a new current scan and solver reply.
Keep the unchanged per-native plant guard during both motion and braking.
Resume propulsion only on a normal in-domain solver reply. Up to 200
consecutive native braking steps are allowed per refusal episode, followed
by the original complete 2,200-step stop if the episode cannot resolve.
Any other error stops the diagnostic and retains its record.

Normal and braking steps share a 24,000-step cap. The whole drive, replay
and audit are bounded to 1,500 wall seconds on Phase CPU2, with nice 19,
one numerical thread, both existing Phase locks and Stage isolation.
A zero-integration first-reply gate and actual remote source readback
precede the single drive. Retain every solver reply, refusal, brake decision,
physical state, contact and observation. Check exact numerical replay and
the original independent audit, plus the refusal and braking journal.

The 0.37 m stop trigger and 0.45 m position / 0.03 m/s final-speed
diagnostic endpoint are unchanged. Report heading difference separately.
No extra tasks, repair retries, raw rays in the online controller, or
formal denominator changes.
