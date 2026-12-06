# Early and delayed observation at matched A1 decision poses

The A1 +1 s case used seed 10060106 and a common verified reset and first lidar packet. The archived early-observation arm used 250 early and 750 later forward-control steps. The follow-up arm held initially and used one predeclared 1,000-step forward control with a fixed small heading correction. The correction was selected using a saved-root prediction before the new physical trial. The follow-up reused the early arm as its comparator and did not repeat it.

| Observation timing | Measured bounds at 40 s (m) | Physical steps | Complete stop steps | Terminal distance (m) | Minimum physical clearance (m) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Early | 0.249623 | 9,600 | 2,200 | 0.322411 | 0.270000 |
| Delayed | 0.269374 | 9,600 | 2,200 | 0.343631 | 0.269587 |

Their actual 40-second roots differ by 0.016218 m and 0.005557 rad, within the registered 0.04 m and 0.035 rad limits. Each independently admitted the same 3,400-step action at the unchanged 0.243534 m prediction threshold and achieved a strict arrival after complete braking. Physical replay is exact, bad contacts are zero, and the restored causal audit covers the whole delayed trajectory using its own observations. The original V2465 technical censor remains recorded.

The observed advantage over the original stationary-observation arm is compatible with more than one observation timing once the vehicle reaches a suitable decision pose. This tested trajectory supports the roles of vehicle pose and causal forecasting. The different steering and measurement histories constrain causal attribution to the two executed policies on this one condition. The earlier factorial readout remains unchanged and supplies the complementary offline comparison. Formal assignment counts are unchanged.

[Earlier factorial comparison](https://github.com/frank8763/phase-/releases/tag/phase-v2462-a-mechanism-claim-readout-readout-20261206) · [Audited physical follow-up](https://github.com/frank8763/phase-/releases/tag/phase-v2466-a-delayed-observation-audit-readout-20261206)
