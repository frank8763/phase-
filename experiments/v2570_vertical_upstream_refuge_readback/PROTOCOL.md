# Recovered shared upstream observation-refuge brake qualification

V2568 recorded a terminal type mismatch while serializing the first
C++ result. Its fixed scope, once marker and archived failure are kept.
Use the same five measured roots and thresholds in this separate
recording-corrected run. No new physical eligibility is assumed.

V2566 found the west's final stopped launch had no valid initial
2,200-step brake. The V2551 actual east/west approach has a common
measured vehicle pose history through native 4,415. At that moving
pose the outside-of-strip geometric lower bound was 0.244737 m.
Freeze the five approach roots 4,015, 4,115, 4,215, 4,315 and 4,415
in both measured phases. Restore each root's exact measured state,
controls and actuator memory without rerunning the plant.

Use the original production predictor and one zero request at each
root. Evaluate original static and domain constraints and the whole
2,200-step brake against the public horizontal actor strip
x in [-5,5], y in [0.8,1.5], with the original footprint, 2 mm
geometric and 0.5 s timing padding. Derive bounds from the public
strip only. Compare the common prefix, actual launch rate, predicted
stopped pose and full control/state hashes across the two phases.
Require complete settled tails, unchanged 0.24353421020226934 m
predictive floor, and zero independent evaluator coverage gap.
Choose the latest common admitted root, keeping every rejected root.
The predicted refuge is a prerequisite for any later actual stopping
and observation attempt under the unchanged 0.15 m physical floor.

No actual integration, new outcome assignment or claim of transit.
One isolated dual-lock CPU2 child at most 420 s after the existing
east capture has closed without active children. CPU5 source and
result Git, independent Release actual readback and exact cleanup
within 1,200 s. Keep all original anchors.
