# V2281 horizon adequacy pilot

The V2281 formal lane used 12 normal native steps at a 0.01 s timestep, or 0.12 s of motion, before the 2,200-step stop. The common tasks span roughly 7–8 m. This bounded `common_01` pilot kept the frozen source, task, safety contract and stop suffix and raised only the normal diagnostic cap to 6,000 steps. The pilot is `formal_task=false` and is excluded from the 48-task paper denominator.

| Method | Outcome | Normal steps | Complete record | Replay/audit | Diagnostic finding |
|---|---|---:|---|---|---|
| RP-CCR | initial entry failure, then bounded search-cap diagnostic | 6,000 in diagnostic | 8,200 in diagnostic | pass/pass in diagnostic | initial 20 s cap rejected, 60 s/300,000-expansion diagnostic ended 4.9708 m from goal |
| DWA | non-arrival | 6,000 | 8,200 steps | pass/pass | final goal distance 5.0908 m, minimum clearance 0.2601 m |
| RPP | safety failure | stopped at 34.01 s | partial native state | unavailable | unchanged `NATIVE_SAFETY_ANOMALY` |
| MPPI | safety failure | stopped at 56.47 s | partial native state | unavailable | unchanged `NATIVE_SAFETY_ANOMALY` |

The pilot resolves the primary diagnosis. A bounded RP-CCR search-cap follow-up raised only the diagnostic wall and expansion cap. It produced the same complete long-horizon evidence package as DWA, with no strict arrival. The old zero-arrival result was structurally uninformative because the normal horizon was only 0.12 s. The longer DWA run shows that a longer horizon alone does not produce arrival. RPP and MPPI expose safety-limited failure modes. RP-CCR still needs an entry/search diagnosis before a long-horizon comparison is possible.

These outcomes are engineering evidence, not a scientific ranking. The pilot has one task, unequal completion, and no common set of successful or validly refused outcomes. No parameter, geometry, safety threshold, source or formal count was changed.

Readout: `runs/v2281_strong_common_comparison/diagnostic/pilot_common_01/PILOT_READOUT.json`. Closure: `runs/v2281_strong_common_comparison/diagnostic/pilot_common_01/PILOT_CLOSURE.json`. Remote SHA and byte-count verification covers 142 pilot files and 95,981,515 bytes. The proof is `runs/v2281_strong_common_comparison/diagnostic/pilot_common_01/PILOT_REMOTE_READBACK_V2.json`.
