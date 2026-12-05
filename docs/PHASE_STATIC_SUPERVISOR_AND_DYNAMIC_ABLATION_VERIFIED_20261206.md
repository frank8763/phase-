# Static fallback and paired dynamic ablation

This report uses the recovered north-to-south RPP record and incorporates the subsequent queue. The earlier report was written while RPP transport was incomplete. [Four-direction original comparison](PHASE_FOUR_DIRECTION_STATIC_20261206.md)

| Course | Method | Original outcome | Expanded fallback outcome | Physical steps | Terminal distance (m) | Fallbacks admitted | Archive |
| --- | --- | --- | --- | ---: | ---: | ---: | --- |
| North → South | DWA | technical censor | safety refusal | 16980 | 0.551 | 0 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2403-vertical-grid-remaining-north-south-full-pose-dwa-20261206) |
| North → South | MPPI | safety refusal | safety refusal | 9395 | 3.738 | 1 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2403-vertical-grid-remaining-north-south-full-pose-mppi-20261206) |
| North → South | RP-CCR-GUIDED | safety refusal | safety refusal | 8725 | 2.147 | 5 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2400-vertical-common-grid-north-south-full-pose-rp-ccr-guided-20261206) |
| North → South | RPP | safety refusal | safety refusal | 7375 | 2.205 | 2 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2400-vertical-common-grid-north-south-full-pose-rpp-20261206) |
| South → North | DWA | safety refusal | safety refusal | 6235 | 4.727 | 16 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2403-vertical-grid-remaining-south-north-full-pose-dwa-20261206) |
| South → North | MPPI | safety refusal | safety refusal | 6550 | 4.808 | 0 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2403-vertical-grid-remaining-south-north-full-pose-mppi-20261206) |
| South → North | RP-CCR-GUIDED | safety refusal | safety refusal | 7230 | 3.256 | 3 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2403-vertical-grid-remaining-south-north-full-pose-rp-ccr-guided-20261206) |
| South → North | RPP | safety refusal | safety refusal | 6210 | 3.284 | 3 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2403-vertical-grid-remaining-south-north-full-pose-rpp-20261206) |

## Dynamic B crossing at −0.30 m

| Policy | Physical steps | Terminal distance (m) | Arrival |
| --- | ---: | ---: | --- |
| Broad forecast, fixed 2,100 steps | 5,625 | 2.339 | No |
| Dense causal history, fixed 2,100 steps | 7,775 | 0.703 | No |
| Dense causal history, goal-aware 2,600 steps | 8,275 | 0.306 | Yes |

The exact pre-intervention prefixes contain 3,475 steps for the forecast contrast and 5,575 for the duration contrast. All three records passed complete braking, exact replay and independent audits. At +0.30 m the goal-aware policy selected the original 2,100 steps. The observed effects apply to the declared periodic conditions. Formal comparison counts are unchanged. [Verified dynamic pair](https://github.com/frank8763/phase-/releases/tag/phase-v2399-fixed-duration-minus30-comparison-20261206)
