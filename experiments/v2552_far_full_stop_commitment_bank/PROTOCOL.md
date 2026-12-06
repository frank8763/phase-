# Whole-tail duration bank on the verified far-phase full-stop root

Use the V2541 actually measured far candidate at native 6,060 through
the full original brake. Fix exactly its same live 0.06 m/s turning
request. Compute commitments of 5, 100, 250, 500, 1,000, 1,500 or
2,100 native steps followed by the complete 2,200-native-step stop.
Use the unmodified V1044 steering dynamics and original actuator.
Check the first 5+2,200 full state and control prediction against the
production C++ gate within 1e-8. Independently reconstruct the stored
first 6,060-step motion and quantized causal history used by the gate.

Construct both original and periodic-contracted actor tubes over each
commitment and full stop. Use only the fixed old causal history for
both. Remainder outside the earliest original forecast is computed
using the same velocity/acceleration relation and, in the periodic arm,
the existing contractor on 40 seconds of measured data. Use matched
poses, full static and dynamic footprint margins and actuation/slew
limits. The original prediction floor and physical margin remain.
Audit truth only after prediction, retaining all durations and
coverage failures. A passing duration is a saved-root certificate.
There are zero new physical steps and zero formal outcomes. Run
only after V2551 closes, one CPU2 isolated dual-lock child of at most
500 seconds. CPU5 archive, actual readback, and exact transport
cleanup within 4,700 seconds, including upstream wait.
