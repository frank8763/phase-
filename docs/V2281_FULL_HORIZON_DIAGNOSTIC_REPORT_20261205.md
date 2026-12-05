# V2281 full-horizon paired diagnostic

'
This bounded diagnostic uses `common_09`, the frozen start `[4.0, -1.9]`, a 6,000-step normal horizon and the unchanged 2,200-step stop suffix. It is development evidence and does not alter the V2281 formal 48-task denominator.

| Method | Normal steps | Stop steps | Arrival | Final goal distance (m) | Minimum clearance (m) | Replay | Independent audit | Classification |
|---|---:|---:|---:|---:|---:|---|---|---|
| RP-CCR | 6,000 | 2,200 | no | 4.878989 | 0.283477 | pass | pass | diagnostic non-arrival |
| DWA | 6,000 | 2,200 | no | 4.870827 | 0.287427 | pass | pass | diagnostic non-arrival |
| MPPI | 6,000 | 2,200 | no | 7.489029 | 0.280691 | pass | pass | diagnostic non-arrival |
| RPP | stopped at 33.99 s | not completed | no | unknown | unknown | unavailable | unavailable | technical safety failure |

DWA now reaches the physical vehicle stage after remapping the frozen bootstrap support module. Its run contains 6,000 solver calls and 8,200 recorded native steps. The prior DWA failures were pre-vehicle import failures and are retained as historical diagnostic attempts.

RPP triggered `NATIVE_SAFETY_ANOMALY` at 33.99 s. The exact native state is retained in `runs/v2281_strong_common_comparison/diagnostic/RPP/full_horizon_common_09_reuse_02/vehicle/FAILED_NATIVE_STATE.npz`. The lane was stopped at the unchanged safety guard.

All three completed lanes have zero bad contacts and exact replay error zero. None reached the strict whole-goal endpoint. The RPP failure and DWA bootstrap repairs are evidence classifications, not formal task successes. The original V2281 paper table remains unchanged.

The local closure manifest is `runs/v2281_strong_common_comparison/diagnostic/FULL_HORIZON_DIAGNOSTIC_CLOSURE_V2.json`. Remote SHA and byte-count readback for the new DWA evidence completed on branch `phase-v2281-rpccr-followup-20261205` at commit `5eede7a387fdc4bf3259587a3f81cc690d90d9b4`. The readback covered the DWA evidence and closure metadata with matching SHA-256 and byte counts. The proof is `runs/v2281_strong_common_comparison/diagnostic/FULL_HORIZON_REMOTE_READBACK_V2.json`.
