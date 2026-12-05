# Shared static fallback and matched dynamic ablation

## Vertical static development

Both candidate sets use the same two physical reference anchors, original safety limits and nominal methods. The shared supervisor adds the fixed 45-command fallback only after the original proposals fail certification. [Original four-direction results](PHASE_FOUR_DIRECTION_STATIC_20261206.md)

| Direction | Method | Original | Expanded fallback | Physical steps | Terminal distance (m) | Accepted fallback actions | Archive |
| --- | --- | --- | --- | ---: | ---: | ---: | --- |
| north → south | RP-CCR-GUIDED | safety refusal | unexecuted | 8725 | 2.147 | 5 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2400-vertical-common-grid-north-south-full-pose-rp-ccr-guided-20261206) |
| north → south | RPP | safety refusal | technical censor | — | — | — | — |
| north → south | DWA | technical censor | unexecuted | — | — | — | — |
| north → south | MPPI | safety refusal | unexecuted | — | — | — | — |
| south → north | RP-CCR-GUIDED | safety refusal | unexecuted | — | — | — | — |
| south → north | RPP | safety refusal | unexecuted | — | — | — | — |
| south → north | DWA | safety refusal | unexecuted | — | — | — | — |
| south → north | MPPI | safety refusal | unexecuted | — | — | — | — |

## Dynamic B crossing at −0.30 m

| Policy | Physical steps | Terminal distance (m) | Arrival |
| --- | ---: | ---: | --- |
| Broad forecast, 2,100 steps | 5,625 | 2.339 | No |
| Denser past history, 2,100 steps | 7,775 | 0.703 | No |
| Denser past history, goal-aware 2,600 steps | 8,275 | 0.306 | Yes |

The forecast contrast shares 3,475 exact measured steps, and the duration contrast shares 5,575. Exact replay and independent audits include the complete stop and causal forecast coverage. At +0.30 m, the earlier goal-aware run already selected the original 2,100-step duration. The evidence supports the two mechanisms in these fixed conditions under the declared periodic actor class. Formal comparison counts and population-level performance remain open. [Matched ablation archive](https://github.com/frank8763/phase-/releases/tag/phase-v2399-fixed-duration-minus30-comparison-20261206)
