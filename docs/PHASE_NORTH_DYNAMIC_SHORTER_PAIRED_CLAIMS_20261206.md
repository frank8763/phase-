# North shifted-west opening with a horizontal dynamic obstacle

Each phase used the same measured prefix within each wave. The two waves start at different stopped states. Both retain the same predictive and physical limits and the full 2,200-step brake.

## Later measured stop

| Phase | Method | Terminal outcome | New motion steps | Solver calls | Distance (m) |
|---|---|---|---:|---:|---:|
| East | RP-CCR | Safety refusal | 0 | 0 | 5.950 |
| East | RPP | Safety refusal | 0 | 0 | 5.950 |
| East | DWA | Safety refusal | 0 | 0 | 5.950 |
| East | MPPI | Unexecuted | — | — | — |
| East | RP-CCR-AXIS | Safety refusal | 0 | 0 | 5.950 |
| West | RP-CCR | Bounded nonarrival | 7200 | 4 | 0.361 |
| West | RPP | Safety refusal | 5500 | 2 | 0.955 |
| West | DWA | Technical censor | — | — | — |
| West | MPPI | Unexecuted | — | — | — |
| West | RP-CCR-AXIS | Bounded nonarrival | 7200 | 4 | 0.361 |

East full RP-CCR versus its axis-only ablation changed motion by +0 steps and reduced terminal distance by +0.000 m. The two arms made 0 and 0 native calls respectively.
West full RP-CCR versus its axis-only ablation changed motion by +0 steps and reduced terminal distance by +0.000 m. The two arms made 4 and 4 native calls respectively.

[Verified wave summary](https://github.com/frank8763/phase-/releases/tag/phase-v2711-north-paired-methods-summary-20261206)

## Natural reset stop

| Phase | Method | Terminal outcome | New motion steps | Solver calls | Distance (m) |
|---|---|---|---:|---:|---:|
| East | RP-CCR | Strict arrival | 9540 | 6 | 0.408 |
| East | RPP | Unexecuted | — | — | — |
| East | DWA | Unexecuted | — | — | — |
| East | MPPI | Unexecuted | — | — | — |
| East | RP-CCR-AXIS | Technical censor | — | — | — |
| West | RP-CCR | Unexecuted | — | — | — |
| West | RPP | Unexecuted | — | — | — |
| West | DWA | Unexecuted | — | — | — |
| West | MPPI | Unexecuted | — | — | — |
| West | RP-CCR-AXIS | Unexecuted | — | — | — |

East has an incomplete auditable ablation pair.
West has an incomplete auditable ablation pair.

[Verified wave summary](https://github.com/frank8763/phase-/releases/tag/phase-v2712-north-paired-reset-departure-summary-20261206)

## Natural reset, 800-step maximum

| Phase | Method | Terminal outcome | New motion steps | Solver calls | Distance (m) |
|---|---|---|---:|---:|---:|
| East | RP-CCR | Safety refusal | 2540 | 17 | 5.892 |
| East | RPP | Safety refusal | 2215 | 16 | 5.716 |
| East | DWA | Safety refusal | 3615 | 9 | 5.989 |
| East | MPPI | Bounded nonarrival | 800 | 13 | 7.796 |
| East | RP-CCR-AXIS | Safety refusal | 2420 | 8 | 5.984 |
| West | RP-CCR | Safety refusal | 2420 | 8 | 5.984 |
| West | RPP | Safety refusal | 1935 | 8 | 5.995 |
| West | DWA | Safety refusal | 3775 | 12 | 6.001 |
| West | MPPI | Bounded nonarrival | 6400 | 42 | 7.091 |
| West | RP-CCR-AXIS | Safety refusal | 2420 | 8 | 5.984 |

East full RP-CCR versus its axis-only ablation changed motion by +120 steps and reduced terminal distance by +0.092 m. The two arms made 17 and 8 native calls respectively.
West full RP-CCR versus its axis-only ablation changed motion by +0 steps and reduced terminal distance by +0.000 m. The two arms made 8 and 8 native calls respectively.

[Verified wave summary](https://github.com/frank8763/phase-/releases/tag/phase-v2716-north-matched-shorter-commitment-summary-20261206)

## Supported claim

The original vertical-corridor comparison found two RP-CCR arrivals and zero arrivals across the six baseline slots. The north static map produced one RP-CCR arrival, while the east static map produced no arrivals in any method. The north dynamic phases above share a single layout. These conditional results describe recorded configurations and budgets. They do not establish overall superiority or support treating repeated starts on one map as independent layout replications.

The history ablation holds the RP-CCR proposal binary and compute ceilings fixed. Its results attribute only the contribution of the periodic-history intersection in this admission policy.

- [Original dynamic corridor comparison](PHASE_VERTICAL_EQUAL_LONG_COMPARISON_20261206.md)
- [Prospective static comparisons](PHASE_TWO_PROSPECTIVE_STATIC_LAYOUTS_20261206.md)
