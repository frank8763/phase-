# V2283 RPP parameter binding diagnostic

The V2282 route pilot revealed that the V2281 RPP v3 bridge included the
MPPI Deadband table. Compile an independent binary with just the include
changed to the registered RPP table. Keep the old source, binary and pilot
outcome intact. The bridge, controller, projection and installed Nav2
version otherwise retain their original code.

Use the first 20 consecutive zero-motion replies in the completed V2282
common_02 journal, identified without inspecting any corrected outputs.
Rebuild the costmap and axle pose for the first frame and verify their
exact saved identities. Call each binary once in its own isolated process.
The control gate requires the old output to reproduce and the repaired
output to command forward motion at or above 0.005 m/s in the original
curvature domain. A solver error or domain violation fails the gate.

If that gate, source readback and a new zero-integration first-frame gate
pass, run one development drive on the identical frozen common_02 route,
sensor frontend, supervisor, step limit, stop, replay and audit as the
V2282 route pilot. Preserve safety thresholds, classify the position/stop
endpoint and heading separately, and retain the original formal counts.
No automatic retry or other method launches. Stop on a safety or technical
error and retain it. No claim about performance across tasks is tested.

Compile once on Phase CPU4 with a 120 s limit. Use Phase CPU2 for sequential
isolated controller calls, vehicle integration, replay and audit with both
Phase locks, one numerical thread and nice 19. Limit the drive to 1,500 s
wall time. Use Phase CPU5 briefly for source and closure readback. No Stage
resources are used. Record all outputs under runs/v2283_rpp_parameter_binding.
