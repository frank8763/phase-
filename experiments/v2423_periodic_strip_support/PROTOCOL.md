# Causal three-observation support bounds on the saved first-A trajectories

Retain the original frequency cells, dense causal y intervals, actor class,
broad motion and dense interval-box forecasts. For each retained frequency
cell, independently transform every nonsingular three-observation subset of
12 evenly spaced available history indices. Each subset bounds the same
harmonic query by signed interval arithmetic, with coefficient residual
and within-cell phase-error allowances. Intersect these valid bounds and
the old tube. A subset bound disjoint from a fourth measured interval can
exclude a frequency cell. No actor truth, future measurement or measured
midpoint is used as online input. Fall back to the old interval result if
the new calculation is unavailable.

Test both actual first-A viewpoints at native 2,250, 2,500, 2,750 and 3,000.
Use all four existing pulse lengths and full 2,200-step stop. Keep the
original predictions, terminal, physical and causal criteria and compare to
the replayed original results. Verify independent analytic waveforms and
offline actor truth for every saved comparison. State no formal or vehicle
result from the analytical test alone. CPU2 original dual-lock isolation
within 360 seconds, CPU5 verified Git and Release and precise transport
clearout. No hardware, no Stage, no training, no extra assignments.
