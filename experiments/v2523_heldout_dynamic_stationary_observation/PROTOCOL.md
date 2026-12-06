# Held-out dynamic physical observation at rest

Use both V2515 registered phases and lidar seeds, the V2513 south-offset map,
and both remotely verified V2522 native-zero entries. Start only after the
V2522 service and owned children have closed. The map and initial MuJoCo
state, model bytes and first noisy packet must match the admitted phase.

Use stationary commands with the existing allocator. Observe for at most
4,000 native steps and scan every five native steps including the terminal
step. Refresh the original 2,200-step zero-command certificate against the
unchanged public strip every 1,000 steps, including at 0 and 4,000. If a
refresh is refused, execute only the remaining last certified stop.
Reconstruct all certificate roots from recorded actuator memory and trace,
and verify each executed span stays within its forecast reserve. Independently
rebuild every range packet from native poses, actor mocap and the original
noise seed. Use the existing causal unknown-ray capsule test on noisy ranges
and compare its timing separately against evaluator-only actor ray attribution.
Report the first individual and first three consecutive observations in the
fixed normal prefix, even if the sensor evidence disagrees with geometry.
Retain both phases and any failures. Actor truth remains on the scene and
audit sides. Unchanged 0.15 m physical and 0.24353421020226934 m prediction
floors, all native safety checks, full-state and contact replay tolerance
1e-8, full 2,200-step settled tail. There are no new navigation assignments
or controller rankings. This qualifies a future delayed-observation entry.

One CPU2 isolated, dual-lock child per phase for at most 480 seconds,
serially. CPU5 performs actual Git and independent Release readback,
including exact cleanup of verified transport files, within 1,800 seconds
total. Preserve historical records and the new raw run as anchors for
future matched comparisons. No hardware, Stage or training.
