# Qualify the new staggered-opening geometry on the Phase model

Verify the closed V2805 geometry ledger and pass every admitted layout,
in its original order, to the unchanged V2727 zero-state and reference
prediction stages. Preserve all three geometry refusals as unexecuted
in this qualification. The only admitted geometry has a north start,
a negative-offset opening and a southbound route.
Preserve its frozen start, goal, map, lidar seed and exact route. Assign
forward gear +1 to each pose using the original V2727 convention.

The isolated Phase compiled model, independent geometry ray checks and
first seeded lidar packet must pass at native zero. The separately
evaluated complete-reference prediction uses the original allocator,
0.24353421020226934 m floor, 24,000-step motion cap and 2,200-step brake.
Keep the physical 0.15 m floor, contact, self and actuator checks.
A prediction is a prerequisite to a separately registered physical
reference. Zero actual vehicle steps, replays, native proposal calls
or method outcome slots.

One CPU2 dual-locked zero-state step with at most 150 seconds and one
CPU2 isolated prediction with at most 600 seconds. One CPU5 dispatcher
with actual Git and independent Release readback and a 1,200-second
outer cap. Preserve all source and result anchors.
