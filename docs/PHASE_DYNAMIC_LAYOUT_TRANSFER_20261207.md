# Transfer of the 2,100-step dynamic comparison

The original shifted north opening and the new east opening are separate layouts. Each layout has two obstacle phases. All methods within a phase used the same measured stationary prefix, route, public geometry and shared motion limits. Native query policies and realized workloads are disclosed per arm.

The east layout passed both prespecified geometry phase checks. The other three new layouts each lacked one phase witness and remain outside the dynamic comparison. The first four east executions were grouped by phase as full RP-CCR and its ablation. The written protocol ordered them by method. The archived slot assignments retain the actual execution order.

| Layout | Assigned | Strict arrival | Safety refusal | Bounded nonarrival | Technical censor | Unexecuted |
|---|---:|---:|---:|---:|---:|---:|
| North | 10 | 1 | 7 | 2 | 0 | 0 |
| East | 10 | 0 | 7 | 3 | 0 | 0 |

## North layout

| Phase | Method | Outcome | New motion steps | Solver calls | Stopped distance (m) |
|---|---|---|---:|---:|---:|
| East | RP-CCR | Strict arrival | 9610 | 8 | 0.335 |
| East | RP-CCR-AXIS | Safety refusal | 2430 | 6 | 5.976 |
| East | RPP | Bounded nonarrival | 6360 | 7 | 3.183 |
| East | DWA | Safety refusal | 5170 | 7 | 6.046 |
| East | MPPI | Bounded nonarrival | 2100 | 13 | 7.675 |
| West | RP-CCR | Safety refusal | 2425 | 20 | 5.982 |
| West | RP-CCR-AXIS | Safety refusal | 2425 | 20 | 5.982 |
| West | RPP | Safety refusal | 1940 | 8 | 5.989 |
| West | DWA | Safety refusal | 6300 | 3 | 5.665 |
| West | MPPI | Safety refusal | 18160 | 48 | 6.004 |

East phase terminal distance reduction for full RP-CCR relative to its axis-only arm was +5.642 m. The strict-arrival difference was +1.

West phase terminal distance reduction for full RP-CCR relative to its axis-only arm was +0.000 m. The strict-arrival difference was +0.

[Verified north outcome ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2723-north-commitment-continuation-paper-readout-20261206)

## East layout

| Phase | Method | Outcome | New motion steps | Solver calls | Stopped distance (m) |
|---|---|---|---:|---:|---:|
| Positive | RP-CCR | Safety refusal | 1655 | 13 | 6.006 |
| Positive | RP-CCR-AXIS | Safety refusal | 1655 | 13 | 6.006 |
| Positive | RPP | Safety refusal | 1350 | 18 | 5.987 |
| Positive | DWA | Safety refusal | 4200 | 2 | 6.012 |
| Positive | MPPI | Bounded nonarrival | 10500 | 38 | 6.269 |
| Negative | RP-CCR | Safety refusal | 1690 | 5 | 5.977 |
| Negative | RP-CCR-AXIS | Safety refusal | 1680 | 3 | 5.988 |
| Negative | RPP | Bounded nonarrival | 7500 | 6 | 0.570 |
| Negative | DWA | Safety refusal | 4200 | 2 | 6.012 |
| Negative | MPPI | Bounded nonarrival | 4200 | 15 | 6.846 |

Positive phase terminal distance reduction for full RP-CCR relative to its axis-only arm was +0.000 m. The strict-arrival difference was +0.

Negative phase terminal distance reduction for full RP-CCR relative to its axis-only arm was +0.010 m. The strict-arrival difference was +0.

[Verified east outcome ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2734-east-dynamic-paired-transfer-summary-20261206)

## East matched-history evidence

The positive phase shared 6,055 full-state samples. No actuator divergence occurred within the common observation interval. Full and axis-only used 13 and 13 native calls and 869 and 869 expansions.

The retained matched decisions did not verify a differing admission for one identical candidate.

The negative phase shared 3,880 full-state samples. The first differing actuator command was at step 3,881. Full and axis-only used 5 and 3 native calls and 350 and 219 expansions.

At step 3,880, the same 5-step proposal carried identical predicted poses and controls. Full history admitted it at 0.252 m, and the axis-only arm refused it at 0.241 m.

The results describe the registered configurations in these two layouts. Overall superiority remains unresolved.
