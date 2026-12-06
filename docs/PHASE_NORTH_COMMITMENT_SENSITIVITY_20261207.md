# North dynamic commitment sensitivity

The caps are repeated development settings on one north layout with two obstacle phases. The later-stop wave has its own start state. All natural-reset rows recreate the corresponding 2,200-step stationary tape and use the same route and registered candidate interfaces.

| Anchor | Commitment maximum | Assigned | Strict arrival | Safety refusal | Bounded nonarrival | Technical censor | Unexecuted |
|---|---:|---:|---:|---:|---:|---:|---:|
| Later measured stop | 3,400 | 10 | 0 | 5 | 2 | 1 | 2 |
| Natural reset stop | 3,400 | 10 | 1 | 0 | 0 | 1 | 8 |
| Natural reset stop | 800 | 10 | 0 | 8 | 2 | 0 | 0 |
| Natural reset stop | 2,100 | 10 | 1 | 7 | 2 | 0 | 0 |

## 2,100-step maximum by method and phase

| Phase | Method | Terminal outcome | New motion steps | Solver calls | Distance (m) |
|---|---|---|---:|---:|---:|
| East | RP-CCR | Strict arrival | 9610 | 8 | 0.335 |
| East | RPP | Bounded nonarrival | 6360 | 7 | 3.183 |
| East | DWA | Safety refusal | 5170 | 7 | 6.046 |
| East | MPPI | Bounded nonarrival | 2100 | 13 | 7.675 |
| East | RP-CCR-AXIS | Safety refusal | 2430 | 6 | 5.976 |
| West | RP-CCR | Safety refusal | 2425 | 20 | 5.982 |
| West | RPP | Safety refusal | 1940 | 8 | 5.989 |
| West | DWA | Safety refusal | 6300 | 3 | 5.665 |
| West | MPPI | Safety refusal | 18160 | 48 | 6.004 |
| West | RP-CCR-AXIS | Safety refusal | 2425 | 20 | 5.982 |

In the east phase, full RP-CCR reached the goal. 0 of the three baseline arms reached the strict goal.
The full versus axis-only contrast changed terminal distance by +5.642 m of reduction, with a strict-arrival difference of +1.

In the west phase, full RP-CCR ended short of the strict goal. 0 of the three baseline arms reached the strict goal.
The full versus axis-only contrast changed terminal distance by +0.000 m of reduction, with a strict-arrival difference of +0.

This sensitivity study estimates the outcomes of the declared systems in these phases. The evidence leaves general superiority unresolved.

[Verified intermediate cohort](https://github.com/frank8763/phase-/releases/tag/phase-v2722-north-mid-transport-resume-summary-20261206)

[Verified earlier cohorts and ablation results](PHASE_NORTH_DYNAMIC_SHORTER_PAIRED_CLAIMS_20261206.md)
