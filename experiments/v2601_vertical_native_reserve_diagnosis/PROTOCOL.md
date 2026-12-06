# Diagnose the causal reserve failure on the captured west RPP trace

Reconstruct the original predictor trajectory at the archived west departure using the recorded RPP query. Repeat on the west DWA trace as a same-phase control. Require the frozen certificates to reproduce exactly. Compare timestamp and root alignment, position and yaw errors, predicted time-aligned reserve and the separate measured clearance over the action and full brake. Require the RPP reserve to reproduce its negative value and the DWA reserve to remain nonnegative. Record the first failing native step and the worst native step. Any additional clearance measurement is diagnostic evidence. Preserve the V2599 technical censor and all original gates.

No vehicle or new solver steps, no retry, zero formal outcomes. One CPU2 isolated double-locked reconstruction up to 300 seconds, and one CPU5 Git and Release readback within 1,600 seconds.
