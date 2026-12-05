# MPPI common_02 route development diagnostic

Use the V2281 registered MPPI controller and plugin with the same
common_02 task, fixed 8.640 m public route, equivalent causal inputs,
frame, physical guard, 20 Hz cadence, 24,000-step cap and 2,200-step
terminal stop as V2286. The prior MPPI straight-line safety termination
and both V2289 component replies remain immutable.

The bounded V2286 stop-and-reobserve supervisor handles the MPPI plugin's
explicit filtered trajectory collision refusal. No refused action reaches
the plant. On that refusal execute zero requests and use fresh observations,
with at most 200 native steps per episode. Reject negative or out-of-domain
commands without sending them to the plant. The existing actuator adapter
and floor of 0.15 m remain in force.

One live zero-integration entry must send an in-domain drive request of
at least 0.005 m/s. One drive afterward on CPU2 with the existing two
Phase locks and namespace, nice 19, one numerical thread and a 1,500 s
wall cap. Stage is outside these resources. All other Phase vehicle jobs
are settled. No retries, new task, tuning, or revision to formal denominators.
Both the independent whole-record and brake journal audit accompany exact
replay for a complete diagnostic. Report partial technical outcomes and
the separately measured stop/position and heading endpoints.
