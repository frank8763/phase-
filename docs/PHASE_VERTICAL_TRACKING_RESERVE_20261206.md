# Static vertical routes with tracking reserve

The new course design used a fixed 0.30 m continuous nominal floor. Both directions retain the original endpoints and vehicle thresholds. Each candidate uses the original small fallback and common supervisor. The new route is the trial intervention.

| Direction | Continuous route clearance (m) | Reference outcome | Reference nominal requests rejected |
| --- | ---: | --- | ---: |
| north → south | 0.321 | arrival | 0 |
| south → north | 0.324 | arrival | 0 |

| Direction | Candidate | Original | New route | Physical steps | Terminal range (m) | Archive |
| --- | --- | --- | --- | ---: | ---: | --- |
| north → south | RP-CCR-GUIDED | safety refusal | arrival | 11050 | 0.318 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2411-static-tracking-reserve-north-south-full-pose-rp-ccr-guided-20261206) |
| north → south | RPP | safety refusal | safety refusal | 7425 | 2.110 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2411-static-tracking-reserve-north-south-full-pose-rpp-20261206) |
| north → south | DWA | technical censor | safety refusal | 16200 | 0.547 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2411-static-tracking-reserve-north-south-full-pose-dwa-20261206) |
| north → south | MPPI | safety refusal | safety refusal | 9525 | 3.742 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2411-static-tracking-reserve-north-south-full-pose-mppi-20261206) |
| south → north | RP-CCR-GUIDED | safety refusal | arrival | 11150 | 0.255 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2411-static-tracking-reserve-south-north-full-pose-rp-ccr-guided-20261206) |
| south → north | RPP | safety refusal | arrival | 9700 | 0.249 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2411-static-tracking-reserve-south-north-full-pose-rpp-20261206) |
| south → north | DWA | safety refusal | safety refusal | 14665 | 0.218 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2411-static-tracking-reserve-south-north-full-pose-dwa-20261206) |
| south → north | MPPI | safety refusal | safety refusal | 7365 | 4.805 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2411-static-tracking-reserve-south-north-full-pose-mppi-20261206) |

The outcomes are paired developments on one map. The two directions and the revised route do not establish population-level superiority. The scope retains the old DWA technical censor and adds no formal trials. [Reference certificate diagnosis](PHASE_JOINT_CROSSING_AND_REFERENCE_DIAGNOSIS_20261206.md)
