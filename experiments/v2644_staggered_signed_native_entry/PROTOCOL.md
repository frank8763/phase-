# Four-method saved-state entry checks on the staggered route

Use the accepted, archived V2639 physical reference from V2642, the registered
signed route, and the shared public raster qualified by V2643. Evaluate only
the measured t0 departure and the first complete 2,200-step brake at the
reverse entry (native step 3,410). Give each method the same measured root,
current 32-ray packet and registered public geometry through its existing
input interface. RPP and MPPI receive the same pose route slice and corrected
public grid. DWA uses the same pose route for its fixed look-ahead subgoal clipped at the next gear change and
current lidar points. RP-CCR receives the public map and same final goal and
runs its native bounded pose planner.

Record native RPP and MPPI returns before the old forward-only wrapper can
drop a valid signed command. Preserve every refusal and every returned zero.
For DWA register both the original frozen forward sampler and a signed
sampler with an absolute-speed Ackermann mask and a -0.1 m/s minimum.
Use the same remaining DWA parameters, objective, target, and causal inputs.
Check all returned pairs against the signed speed/curvature contract, then
score only signed in-domain commands under the same original prediction
floor and complete brake for fixed 5 and 320 native-step prefixes.
Use four fresh MPPI calls per root to show the actual range of returns.

This is bounded capability evidence. It does not assign an arrival, infer
route completion, or add formal denominators. One CPU2 isolated, dual-locked
screen of at most 600 seconds, with CPU5 freeze, proof readback and cleanup
in at most 2,400 seconds. No new vehicle integration.
