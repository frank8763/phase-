# Causal axis-memory ablation in two moving-obstacle layouts

Each pair shares its compiled map, registered phase, lidar seed, measured departure history,
public route follower, actuator, prediction gate and full 2,200-step retained brake.
The changed element is the axis-history memory used by the same causal forecaster.
The south-offset baseline keeps the original technical-censor records alongside its
supplemental independent evidence. Physical development arms have separate denominators.

| Layout | Phase | Memory outcome | Ablation outcome | Exact common steps | Additional memory steps | Memory distance (m) | Ablation distance (m) |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| south_offset_gate | away_from_wall_at_start | safety_refusal | safety_refusal | 3825 | 25 | 6.904840 | 6.927497 |
| south_offset_gate | near_wall_at_start | safety_refusal | safety_refusal | 3790 | 70 | 6.896051 | 6.951498 |
| vertical_offset_corridor | horizontal_east_limit | safety_refusal | safety_refusal | 4210 | 670 | 5.819964 | 6.350942 |
| vertical_offset_corridor | horizontal_west_limit | safety_refusal | safety_refusal | 4740 | 170 | 5.798630 | 5.931404 |

## Interpretation

The primary endpoint is strict pose arrival after the complete stop. Additional moving steps and
final distance describe progress within a pair. The two phases on one map share a layout and
vehicle family. The available comparisons do not establish a cross-layout success-rate ordering.
The saved far stopped root's duration bank did not extend the first five-step commitment
under either actor envelope. No formal assignment was added.
