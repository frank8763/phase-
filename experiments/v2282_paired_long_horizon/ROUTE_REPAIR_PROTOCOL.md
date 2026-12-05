# V2282 common_02 route repair

One RPP development diagnostic on the exposed common_02 geometry and actor
phase. Geometry preparation uses Phase CPU4. The sole simulation worker uses
Phase CPU2, one numerical thread and the existing Phase mount and network
isolation. CPU3 and the sibling CPUs stay outside this scope.

Use the previously registered public-only route search, measured rear-axle
frame, physical footprint and current-ray costmap frontend. Both the fixed
route and the online observation use public geometry or measured state.
Preserve the V2281 RPP solver binary and its numerical settings. The experiment
changes the route, request frame, costmap and dispatch period together.

The route certificate admits only one forward segment with a continuous
static clearance bound of at least 0.22 m. The first path measures 8.64 m.
Allow 240 s of simulated control (24,000 native steps), about twice the
nominal duration at 0.08 m/s, and use the existing 0.37 m stop trigger within
the 0.45 m diagnostic radius. Record terminal heading error separately.
Normal command cadence is five native steps with a causal packet at each
dispatch. Preserve the original physical floor of 0.15 m and the registered
2,200-step stop. No threshold changes, seed selection or automatic retry.

First verify the exact startup path and one live solver reply at native
zero. The single drive attempt requires that receipt and a fresh exclusive
output directory. Keep the failed native state on safety termination.
A completed sequence requires exact replay and the separate audit process.
This result is outside both formal counts and the original V2282 paired
cohort. A successful RPP development result can inform a later MPPI gate.
