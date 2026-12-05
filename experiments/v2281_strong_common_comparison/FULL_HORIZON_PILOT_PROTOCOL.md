# V2281 full-horizon pilot protocol

Status: bounded diagnostic pilot. This scope does not alter the V2281 formal
48-task denominator or reclassify any closed task.

The formal runner used twelve normal native steps before the 2,200-step stop
suffix. At the 0.01 s native timestep, that is 0.12 s of movement for tasks
whose start-to-goal distances are roughly 7 to 8 m. A strict-arrival count of
zero from that runner cannot distinguish a controller failure from an
insufficient horizon.

This pilot runs the same frozen task definitions, source identities, sensor
producer, vehicle, safety checks and stop suffix for `common_01`. Each lane
uses a 6,000-step normal cap and 2,200-step complete stop. Every output is
marked `formal_task=false` and `diagnostic_full_horizon=true`.

The pilot records final goal distance, strict arrival, minimum clearance,
complete native record, exact replay and independent audit. It does not tune
parameters, change geometry, lower safety thresholds, replace a solver, or
merge its result into the formal paper table. A safety anomaly stops only that
lane and preserves its native failure state.

CPU lanes remain RP-CCR 0, DWA 1, RPP 2 and MPPI 3. Stage remains hidden. The
pilot is finite and ends after the four lanes close or fail.
