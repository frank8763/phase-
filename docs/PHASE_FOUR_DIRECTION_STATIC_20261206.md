# Four-direction static development comparison

All four physical reference runs arrived. The 16 candidate assignments produced three full-pose arrivals, 12 safety refusals and one zero-step technical censor. The three arrivals occurred on the west-to-east route. Each completed run retained full recording, a 2,200-step stop, exact replay and the required independent audits. The archived technical censor occurred at DWA source binding before step one.

| Candidate | Arrival | Safety refusal | Technical censor | Unexecuted |
| --- | ---: | ---: | ---: | ---: |
| RP-CCR-GUIDED | 1 | 3 | 0 | 0 |
| RPP | 1 | 3 | 0 | 0 |
| DWA | 1 | 2 | 1 | 0 |
| MPPI | 0 | 4 | 0 | 0 |

| Route | Method | Classification | Physical steps | Terminal range (m) | Terminal yaw error (rad) | Measured minimum clearance (m) | Verified archive |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| West → East | REFERENCE | arrival | 12,620 | 0.338 | 0.101 | 0.309 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2330-west-east-aligned-reference-20261206) |
| West → East | RP-CCR-GUIDED | arrival | 12,620 | 0.338 | 0.101 | 0.309 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2330-west-east-aligned-rp-ccr-guided-20261206) |
| West → East | RPP | arrival | 10,740 | 0.339 | 0.041 | 0.310 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2330-west-east-aligned-rpp-20261206) |
| West → East | DWA | arrival | 16,250 | 0.331 | 0.138 | 0.300 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2330-west-east-aligned-dwa-20261206) |
| West → East | MPPI | safety refusal | 11,600 | 4.769 | 0.013 | 0.254 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2330-west-east-aligned-mppi-20261206) |
| East → West | REFERENCE | arrival | 12,795 | 0.050 | 0.137 | 0.189 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2330-east-west-aligned-reference-20261206) |
| East → West | RP-CCR-GUIDED | safety refusal | 11,880 | 0.789 | 0.486 | 0.279 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2330-east-west-aligned-rp-ccr-guided-20261206) |
| East → West | RPP | safety refusal | 9,980 | 0.775 | 0.457 | 0.283 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2330-east-west-aligned-rpp-20261206) |
| East → West | DWA | safety refusal | 18,065 | 0.248 | 0.242 | 0.264 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2330-east-west-aligned-dwa-20261206) |
| East → West | MPPI | safety refusal | 9,810 | 4.785 | 0.025 | 0.257 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2330-east-west-aligned-mppi-20261206) |
| North → South | REFERENCE | arrival | 11,445 | 0.189 | 0.144 | 0.270 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2396-vertical-static-north-south-full-pose-reference-20261206) |
| North → South | RP-CCR-GUIDED | safety refusal | 8,630 | 2.191 | 0.117 | 0.290 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2396-vertical-static-north-south-full-pose-rp-ccr-guided-20261206) |
| North → South | RPP | safety refusal | 7,365 | 2.207 | 0.162 | 0.264 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2396-vertical-static-north-south-full-pose-rpp-20261206) |
| North → South | DWA | technical censor | 0 | — | — | — | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2396-vertical-static-north-south-full-pose-dwa-20261206) |
| North → South | MPPI | safety refusal | 9,300 | 3.747 | 0.050 | 0.258 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2397-vertical-continuation-north-south-full-pose-mppi-20261206) |
| South → North | REFERENCE | arrival | 11,500 | 0.204 | 0.137 | 0.257 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2397-vertical-continuation-south-north-full-pose-reference-20261206) |
| South → North | RP-CCR-GUIDED | safety refusal | 7,190 | 3.275 | 0.049 | 0.273 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2397-vertical-continuation-south-north-full-pose-rp-ccr-guided-20261206) |
| South → North | RPP | safety refusal | 6,195 | 3.286 | 0.049 | 0.265 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2397-vertical-continuation-south-north-full-pose-rpp-20261206) |
| South → North | DWA | safety refusal | 6,010 | 4.789 | 0.274 | 0.285 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2397-vertical-continuation-south-north-full-pose-dwa-20261206) |
| South → North | MPPI | safety refusal | 6,705 | 4.794 | 0.042 | 0.255 | [Read back](https://github.com/frank8763/phase-/releases/tag/phase-v2397-vertical-continuation-south-north-full-pose-mppi-20261206) |

The reference demonstrates physical feasibility under the replayed command sequence. All candidates share the public route, initial state, first measurement, and full predictive-brake threshold for each direction. The 0.15 m measured physical threshold and the 0.243534 m conservative prediction threshold govern different quantities. These are four directions in one development arena. Formal task counts and independent validation remain unchanged.

At the two archived north-to-south RP-CCR-GUIDED and RPP refusal roots, the common production gate admitted 5 and 7 of 45 symmetric-grid commands respectively. At their fully settled roots it admitted 45 and 21. The best legal predictions at each tested candidate or arclength-matched reference root matched the independent state and control predictor across 2,205 points. The finite-grid result identifies a gap in the original proposal bank at the two measured roots. Whole-course recovery is evaluated separately with the same expanded fallback for all methods. [Static root and certificate evidence](https://github.com/frank8763/phase-/releases/tag/phase-v2398-vertical-refusal-readout-20261206)
