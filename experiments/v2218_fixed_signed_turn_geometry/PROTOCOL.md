# Renewed work: fixed signed-turn applicability experiment

The human explicitly renewed experimental work after V2217. This new scope
does not reopen any old frozen source/window, grant original-vehicle authority,
or count toward common120/mechanism20/new8. One CPU4 nice19 standard-library
geometry experiment,120s hard alarm, one attempt, output <=8KiB, existing
S2152+S2181 joint2MiB. TURNING_APPLICABILITY_PRECHARGE reserves32KiB before output.

Question: can the declared orientation-state representation accommodate a
substantive turn in either direction from the actual common01 origin, rather
than only the micrometre bump with fixed final heading? Test BOTH fixed signs,
not selecting a successful sign. Use the saved straight-return speed schedule
and its exact total0.6m arc length. Constant moving curvature +/-1/6m^-1 gives
terminal yaw +/-0.1rad, exceeding the original0.035rad tracking tolerance;
this is a declared new endpoint requirement, not an old optimizer weight sweep.
Stationary first/last intervals retain curvature0. No optimizer runs.

Use the unchanged public10rectangles/9circles/[-5,5] arena, body halfsizes
0.44/0.375m and rear-to-body0.3m, clearance0.24353421020226934m. Independently
compute exact separated polygon/circle distances without importing old geometry.
Evaluate6001 uniform arc samples for each sign. Every body point moves at most
(1+rmax*abs(curvature))*ds; subtract half-grid motion from the sampled minimum
to bound continuous ideal spatial clearance. A sampled violation is REFUSED;
a lower bound below threshold with no sampled violation is UNRESOLVED, never
PASS. No physical dynamics, unknown actor, actuator, original conservative
prediction,2200stop or200errorstop qualification follows from ideal geometry.

One fixed occupied-body circle at the initial body centre must reject both
signs before any prospective optimizer. Also check initial rectangle/rectangle,
rectangle/circle and arena distances on analytically specified shapes, and
speed/acceleration/curvature bounds on saved nodes. Source/input hashes retained.
No source qualification, old function/controller/NN/renderer/plant/replay/audit,
remote upload or recording-codec work. Report both signs even if both fail;
no sign/curvature/distance/grid/threshold retry in this scope.
