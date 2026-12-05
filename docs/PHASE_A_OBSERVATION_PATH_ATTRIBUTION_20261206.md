# Active observation and planned vehicle motion on the A crossings

Both observation arms begin from the same full reset and measured first packet within a condition. The active arm changes the early motion and the measurements it receives. The archived A1 results give four active-arm arrivals and four stationary-arm safety refusals. All eight complete 2,200-step braking tails, exact replays and independent audits.

| A1 phase and seed | Decision time | Stationary path/stationary envelope | Stationary path/active envelope | Active path/stationary envelope | Active path/active envelope |
| --- | ---: | ---: | ---: | ---: | ---: |
| +1 s, 10060106 | 37.5 s | 0.1734 | 0.0928 | **0.3043** | 0.2220 |
| +1 s, 10060106 | 40 s | 0.0807 | 0.1129 | 0.2136 | **0.2496** |
| +2 s, 10060106 | 37.5 s | 0.0365 | 0.1926 | 0.1652 | **0.3202** |
| +1 s, 10060107 | 37.5 s | 0.2068 | 0.0927 | **0.3325** | 0.2219 |
| +1 s, 10060107 | 40 s | 0.0784 | 0.1116 | 0.2110 | **0.2482** |
| +2 s, 10060107 | 37.5 s | 0.0378 | 0.1775 | 0.1667 | **0.3076** |

Values are conservative actor clearances in metres. Bold marks a numerical pass through every original gate, including the 0.243534 m prediction floor. The two diagonal columns reconstruct the original live scores exactly. The other columns exchange only the same-time actor envelope while keeping the original vehicle path and its static, terminal-pose and actuator checks. Open markers show those substitutions. All source envelopes contain the observed actor trajectory over the evaluated horizon. The substituted envelopes are offline evidence.

Across the six jointly measured checkpoints, the original stationary and active certificates pass 0/6 and 4/6. Applying the active envelope to the stationary path passes 0/6. Applying the stationary envelope to the active path passes 2/6. These are deterministic checkpoint comparisons within four controlled development conditions.

![A1 actor-envelope and vehicle-path attribution](figures/phase_a_observation_path_attribution_20261206.png)

## Second start at the registered 30-second decision

| Phase advance | Arm | Actor clearance (m) | Recorded steps | Final distance (m) | Audited physical endpoint |
| ---: | --- | ---: | ---: | ---: | --- |
| +0 s | stationary | -0.047036 | 5,200 | 2.800590 | safety refusal |
| +1 s | stationary | -0.004239 | 5,200 | 2.800590 | safety refusal |
| +0 s | active | 0.246327 | 8,600 | 0.071411 | arrival |
| +1 s | active | 0.290574 | 8,600 | 0.071411 | arrival |

At the second start the sensing seed is fixed at 10060001. The original technical censors remain in their ledgers. Both supplements use the original complete recordings and produce zero new vehicle steps. These experiments support a mechanism claim for the tested periodic crossings. A whole-algorithm ranking requires a shared dynamic task pool and full online baseline runs. Formal assignment counts are unchanged.
