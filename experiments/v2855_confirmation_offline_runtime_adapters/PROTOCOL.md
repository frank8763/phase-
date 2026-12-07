# V2855 G1 offline adapter checks

Use the frozen V2852 inputs, the V2853 source audit and the V2854 input
adapter. CPU4 checks the scene XML overlay and the two tracking coordinate
frames. CPU5 checks the causal lidar adapter, library and source identities,
and the DWA input path. CPU6 checks the decision and brake boundary using
synthetic time and authority records. Run the three lanes independently,
with at most 600 wall seconds per lane and 4 MiB retained results in total.

Use no vehicle instance, MuJoCo model, controller solve, native forecast,
physics replay, vehicle queue, CPU2, or Stage resource. The checks use XML
as data, frozen lidar noise on synthetic arrays, and injected test stubs for
the tracking and controller boundaries. They verify the candidate adapter
assembly while retaining all V2852 thresholds and registered assignments.
Keep all gate results and record any failed interface check.

Runtime evidence such as compiled model properties, real packet parity,
native RNG behavior, loader capture, timeout recovery, full-state replay and
independent physical/causal audit belongs to a later authorized G2.
