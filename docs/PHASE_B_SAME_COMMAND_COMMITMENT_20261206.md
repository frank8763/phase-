# Same-command commitment-length ablation at B

B uses the registered +0.30 m/−4 s crossing and lidar seed 10060104. Both arms start from the same measured causal root and request the same forward speed and zero yaw. The long comparator certifies 2,100 forward steps and the complete brake in one action. The short arm recertifies five forward steps and the complete brake at every checkpoint, with the original actor tube and thresholds.

| Arm | Whole outcome | Actual vehicle steps | Complete brake | Final distance (m) | Minimum measured clearance (m) |
| --- | --- | ---: | ---: | ---: | ---: |
| Long commitment | Arrival | 8,175 | 2,200 | 0.103309 | 0.261006 |
| Five-step recertification | Safety refusal | 6,100 | 2,200 | 1.722813 | 0.261006 |

The exact measured prefix extended to 3,900 native steps, including all common forward commands before refusal. Both trajectories passed exact replay, independent audits and complete braking with zero bad contacts. At the short arm's first refusal, the predicted actor clearance was 0.242769 m. The original prediction floor was 0.243534 m. Archive 470796247 contains the short arm.

![Audited timing and prediction margin](figures/phase_b_same_command_commitment_20261206.png)

The controlled contrast supports the benefit of certifying a longer action in this crossing. Both arms use the same forward command and forecast before their first physical divergence.

| Native proposal | Duration (steps) | Safely predicted | Terminal pose passed | Actor bound (m) | Predicted terminal distance (m) |
| --- | ---: | --- | --- | ---: | ---: |
| DWA | 5 | yes | no | 0.264577 | 1.738442 |
| DWA | 1,600 | no | no | 0.085732 | 1.583630 |
| DWA | 2,100 | no | no | 0.027289 | 1.533580 |
| MPPI | 5 | yes | no | 0.264540 | 1.738497 |
| MPPI | 1,600 | no | no | 0.094027 | 1.596331 |
| MPPI | 2,100 | no | no | 0.051782 | 1.550368 |
| RPP | 5 | yes | no | 0.263292 | 1.737066 |
| RPP | 1,600 | no | yes | 0.206292 | 0.182185 |
| RPP | 2,100 | yes | yes | 0.315419 | 0.320034 |

The duration bank uses one archived command per native method and zero new vehicle integration. These scores characterize those commands at the measured root.

This development setting uses a declared periodic actor and one previously studied condition. A full online RP-CCR comparison across new environments remains open. The formal assignment count is unchanged.
