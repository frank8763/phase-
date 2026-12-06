# Isolated vehicle qualification on the four newer Phase layouts

Require V2726 to close with independently verified Git and Release
readback. Process every geometry-qualified layout in its registered
order. The earlier geometry refusals, if any, remain unexecuted here.
Use the entry pose, goal, public layout, lidar seed and route exactly.
The forward path is represented in the native interface with a +1
direction for every pose. No coordinates, yaw or clearances change.

On CPU2 under both original locks, bind the exact isolated compiled
geometry and the first real simulated lidar packet. Verify native state,
full footprint, contact and self margins, model bindings and scene
ray checks. Run the original frozen reference predictor and maintain the
0.24353421020226934 m predictive floor and the complete 2,200-step
brake. Track zero-state and prediction coverage separately for all
four layouts. Vehicle motion and formal method outcomes remain zero
for this qualification. A passed reference prediction makes the
layout eligible for a separate physical reference wave.

Each layout has at most 150 seconds for native-zero qualification and
600 seconds for prediction. CPU5 waits for upstream readback and owns
dispatch, outcome logging, actual Git and independent Release readback
within 7,200 seconds after that dependency. Preserve all archives
and original anchors.
