# Full-stop receding restart on the two registered vertical-route phases

V2556 found that the original refused command and a separate stationary
reserve both qualify at each V2551 measured full-stop root. The public
lane intersection did not change those margins. Use only the original
causal forecast, without the intersection or phase-specific oracle timing.

Keep both original registered phases, maps, sensors, state, route, and
pose threshold. Reproduce the original policy through the first complete
stop and require exact agreement with its state, control, actor, contact,
root, and lidar history. The first online request uses the phase's
original refused command. Require exact reproduction of the two V2556
stopped-root certificates. Then use the same public route follower at
five-native-step intervals. On refusal, consume the entire latest
certified 2,200-step brake. At any stopped root, moving requires both a
fresh stationary reserve and a fresh motion certificate. Continue
causal observations during each brake. Attempt at most three departures
after the matched full stop and cap total moving steps at the original
12,000 including the common prefix. Do not wait past a certified tail
or execute unadmitted motion. Stop after a pose-triggered full brake,
cap, tracking fault, or an ineligible stopped root. Strict arrival is
the original .45 m/.15 rad state after the full stop with terminal
translation speed at most .03 m/s.

Development reference outcomes only. No existing result or formal
assignment changes. Preserve actual arrival, safety refusal, other
nonarrival, technical censor and unexecuted separately. Require
complete records, exact native state/control/mocap/contact replay,
independent body/contact/root audit and independent causal verification
of every authority span, including all intermediate brakes. The
prediction floor stays 0.24353421020226934 m and the physical floor stays
0.15 m. Truth is reserved for the audit and physics.

One isolated dual-lock CPU2 child per phase, serially, at most 1,500
seconds each. CPU5 scheduler, Git and independent Release actual
readback and precise cleanup of temporary transport copies. Combined
scope at most 4,150 seconds and 2 GiB new evidence. Keep all original
physical anchors. Do not proceed to the second phase after a technical
failure in the first.
