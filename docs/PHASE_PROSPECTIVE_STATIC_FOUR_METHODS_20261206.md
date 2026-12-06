# Four-method static comparison on the north shifted-west opening

The four candidates started from the same measured zero state, compiled static scene and first noisy lidar packet. They shared the public route, nine motion durations up to 3,400 native steps, a 24,000-step motion cap, the original prediction and physical clearance gates and a complete 2,200-step brake. RP-CCR used route-guided candidates and the independent exact predictor. RPP and signed DWA queried once per decision. MPPI queried up to twelve times and selected the first admitted proposal.

| Method | Outcome | Stopped distance (m) | Heading error (rad) | Minimum actual clearance (m) | Exact replay steps | Native solver calls |
|---|---|---:|---:|---:|---:|---:|
| RP-CCR | Strict arrival | 0.374069 | 0.130968 | 0.356291 | 11,760 | 4 |
| RPP | Bounded nonarrival | 3.868652 | 1.427588 | 0.358439 | 9,000 | 3 |
| DWA | Bounded nonarrival | 3.161822 | 0.229291 | 0.271952 | 15,460 | 8 |
| MPPI | Bounded nonarrival | 5.789433 | 0.304399 | 0.508456 | 26,160 | 25 |

Outcomes by recorded class were 1 strict arrival, 0 safety refusal, 3 bounded nonarrival, 0 technical censor, 0 unexecuted. All four completed the full stop, had zero bad contacts and passed exact full-state replay and the independent physical and causal audits.

This wave adds four validation assignments on one prospectively registered map in the same arena family. The older locked formal denominator is unchanged. The comparison evaluates the configured systems under the shared supervisor. The earlier held-out DWA arrival and the original censored and unexecuted slots remain in the record. The study still requires cross-map replication and separate mechanism comparisons with matched input and compute budgets to support an overall advantage claim.

- [Independent reference archive](https://github.com/frank8763/phase-/releases/tag/phase-v2675-prospective-braked-reference-physical-north-shifted-west-opening-physical-20261206)
- [RP-CCR physical archive](https://github.com/frank8763/phase-/releases/tag/phase-v2678-prospective-static-four-methods-rp-ccr-physical-20261206)
- [RPP physical archive](https://github.com/frank8763/phase-/releases/tag/phase-v2678-prospective-static-four-methods-rpp-physical-20261206)
- [DWA physical archive](https://github.com/frank8763/phase-/releases/tag/phase-v2678-prospective-static-four-methods-dwa-physical-20261206)
- [MPPI physical archive](https://github.com/frank8763/phase-/releases/tag/phase-v2678-prospective-static-four-methods-mppi-physical-20261206)

![Goal distance and final pose](../runs/v2680_prospective_static_paper/drive/PROSPECTIVE_STATIC_COMPARISON.svg)
