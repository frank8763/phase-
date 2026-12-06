# Shared-departure physical qualification

Use the shared 28-second departure found by V2527 on the two original
held-out phase and seed assignments. Run only after V2527 actually
verifies its result and rank. This is a new launch-state qualification
for the shared reference, using neither V2523's 40-second observer
window nor V2524's 12-second early bootstrap. Preserve those technical
failures and their unused physical steps. Preserve the startup stop
from the original V2525 dependency as well.

Check initial model bytes, full state, packet, public geometry and hold
certificate against V2522. Apply only zero speed and yaw during the
2,800-step wait, renewable at steps 0, 1,000, 2,000 and 2,800.
The existing zero-command predictor provides an unchanged 2,300-step
forecast including the entire 2,200-step physical brake. An unsuccessful
renewal consumes only the previously certified reserve. End each run
with the full 2,200-step tail from its last accepted root. Independently
verify the pose drift at the intended departure, reconstruct exact sensor
packets, time of actual actor-return and causal unknown-ray streaks,
forecast root/control hashes, contact, full-state replay, physical
clearance and settled state. Truth stays on the scene and audit sides.
All original thresholds remain. No navigation outcome until a separate
moving reference and matched controller experiment.

Two CPU2 isolated dual-lock children, serial, each at most 480 seconds
including independent audits. CPU5 archives and actually reads back each
individual run plus the aggregate, with exact cleanup of temporary
transport copies, within 2,100 seconds including prior closure wait.
Retain new physical anchors and old evidence. Phase only.
