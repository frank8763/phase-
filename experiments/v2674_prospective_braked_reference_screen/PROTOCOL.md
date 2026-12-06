# Pose-aware static reference and full braking qualification

Use the two V2673 geometry-qualified routes, in registered order, on
the original prospective maps and task seeds. Preserve the third
geometry refusal and all original V2670 dispositions. The V2672
physical interruption remains closed in its original layout and scope.

First bind each public map, actual zero state and noisy lidar using
the frozen V2513 admission. Then reconstruct the exact zero-state
actuator memory and simulate the signed contour and heading tracking
law from V2636 in the original common production predictor. Use one
fixed configuration at 0.06 m/s forward, 0.04 m/s reverse and 0.18 m
tracking response. Require intermediate cusp alignment, a complete
2,200-step brake in each gear, a final strict stopped pose, and the
original static prediction clearance and physical floors. Cap the
entire predicted schedule at 24,000 native steps including brakes.
Record every qualification and failure and save exact admitted commands.
There are no new physical steps or formal method allocations. A
separately registered physical reference must independently certify
each motion block from its measured state and retain the full brake.

CPU2 isolated and dual locked, 150 s per zero-state check and 600 s per
prediction. CPU5 waits for the signed geometry readback, then verifies
all Git and independent Release artifacts within 30,000 s overall.
