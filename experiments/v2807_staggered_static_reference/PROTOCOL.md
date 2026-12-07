# Measure one complete reference on the new north staggered opening

Wait for V2806's verified terminal qualification. Run the only admitted
north layout once, with the published map, native-zero state, seeded first
lidar packet, exact forward route and complete-reference predictor.
Retain all four original geometry outcomes. Keep every unqualified
layout unexecuted and skip physical execution if the registered north
reference has no admitted full prediction.

Reuse the V2675 measured reference and the V2729 independent audit
entry. Apply the original static, actuator, self, contact, root and full
2,200-step brake gates. Keep the 0.15 m physical and 0.24353421020226934 m
prediction floors, 0.45 m and 0.15 rad strict pose goal, and stopped
speed requirement. Record the whole trajectory, exact replay and both
independent audits. No moving actor, new proposal, formal assignment,
retry or parameter change.

Use one CPU2 isolated dual-lock capture under 2,400 seconds and one
CPU5 dispatcher with a 600-second qualification wait and a 3,600-second
outer cap. Bind and verify Git and independent Release before dispatch
and on terminal closure.
