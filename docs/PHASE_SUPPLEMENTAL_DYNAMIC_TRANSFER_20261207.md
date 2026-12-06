# Supplemental dynamic transfer

The south, west and north offset layouts each have two registered actor phases. The four methods and the RP-CCR axis-only arm use the same measured stationary prefix, public map, signed route, motion domain and complete 2,200-step brake within each phase. Full and axis-only RP-CCR share the original proposer and work caps.

| Layout | Assigned | Strict arrivals | Safety refusals | Bounded nonarrivals | Technical censors | Unexecuted |
|---|---:|---:|---:|---:|---:|---:|
| North Offset | 10 | 2 | 6 | 2 | 0 | 0 |
| South | 10 | 3 | 7 | 0 | 0 | 0 |
| West | 10 | 3 | 6 | 1 | 0 | 0 |

The earlier north and east comparison remains a separate development record. It reported 1 strict north arrival and 0 strict east arrivals in ten slots per layout. [Earlier two-layout comparison](PHASE_DYNAMIC_LAYOUT_TRANSFER_20261207.md)

The figure shows terminal goal distance. Its 0.45 m marker is the distance component of strict stopped arrival. The original heading, speed, replay and physical gates also apply.

## South

| Phase | Method | Outcome | New motion steps | Native calls | Terminal distance (m) |
|---|---|---|---:|---:|---:|
| Positive | RP-CCR | Safety refusal | 1700 | 7 | 6.042 |
| Positive | RP-CCR-AXIS | Safety refusal | 1700 | 7 | 6.042 |
| Positive | RPP | Safety refusal | 1360 | 4 | 6.051 |
| Positive | DWA | Safety refusal | 4200 | 3 | 6.083 |
| Positive | MPPI | Safety refusal | 12760 | 21 | 6.043 |
| Negative | RP-CCR | Strict arrival | 8860 | 6 | 0.422 |
| Negative | RP-CCR-AXIS | Strict arrival | 8860 | 6 | 0.422 |
| Negative | RPP | Strict arrival | 7500 | 5 | 0.326 |
| Negative | DWA | Safety refusal | 4200 | 2 | 6.083 |
| Negative | MPPI | Safety refusal | 12420 | 38 | 6.077 |

| Phase | Baseline | Full RP-CCR arrival difference | Full RP-CCR distance reduction (m) |
|---|---|---:|---:|
| Positive | RPP | +0 | +0.009 |
| Positive | DWA | +0 | +0.041 |
| Positive | MPPI | +0 | +0.001 |
| Negative | RPP | +0 | -0.096 |
| Negative | DWA | +1 | +5.661 |
| Negative | MPPI | +1 | +5.655 |

The positive phase shares 6,100 exact native samples. Controls agreed over the common tape. Full and axis-only made 7 and 7 calls and expanded 473 and 473 nodes.

The negative phase shares 13,260 exact native samples. Controls agreed over the common tape. Full and axis-only made 6 and 6 calls and expanded 293 and 293 nodes.

[Verified south ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2746-south-dynamic-paired-transfer-summary-20261206)

## West

| Phase | Method | Outcome | New motion steps | Native calls | Terminal distance (m) |
|---|---|---|---:|---:|---:|
| Positive | RP-CCR | Strict arrival | 8780 | 9 | 0.357 |
| Positive | RP-CCR-AXIS | Strict arrival | 8780 | 9 | 0.357 |
| Positive | RPP | Strict arrival | 7500 | 5 | 0.165 |
| Positive | DWA | Safety refusal | 3965 | 10 | 6.076 |
| Positive | MPPI | Safety refusal | 12500 | 46 | 6.087 |
| Negative | RP-CCR | Safety refusal | 1625 | 7 | 6.075 |
| Negative | RP-CCR-AXIS | Safety refusal | 1625 | 7 | 6.075 |
| Negative | RPP | Safety refusal | 1320 | 12 | 6.067 |
| Negative | DWA | Bounded nonarrival | 4340 | 8 | 6.072 |
| Negative | MPPI | Safety refusal | 11860 | 50 | 6.100 |

| Phase | Baseline | Full RP-CCR arrival difference | Full RP-CCR distance reduction (m) |
|---|---|---:|---:|
| Positive | RPP | +0 | -0.192 |
| Positive | DWA | +1 | +5.720 |
| Positive | MPPI | +1 | +5.731 |
| Negative | RPP | +0 | -0.008 |
| Negative | DWA | +0 | -0.003 |
| Negative | MPPI | +0 | +0.025 |

The positive phase shares 13,180 exact native samples. Controls agreed over the common tape. Full and axis-only made 9 and 9 calls and expanded 365 and 365 nodes.

The negative phase shares 6,025 exact native samples. Controls agreed over the common tape. Full and axis-only made 7 and 7 calls and expanded 455 and 455 nodes.

[Verified west ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2747-west-dynamic-paired-transfer-summary-20261206)

## North Offset

| Phase | Method | Outcome | New motion steps | Native calls | Terminal distance (m) |
|---|---|---|---:|---:|---:|
| Positive | RP-CCR | Safety refusal | 1715 | 10 | 6.016 |
| Positive | RP-CCR-AXIS | Safety refusal | 1715 | 10 | 6.016 |
| Positive | RPP | Safety refusal | 1395 | 11 | 6.005 |
| Positive | DWA | Safety refusal | 4295 | 7 | 6.041 |
| Positive | MPPI | Bounded nonarrival | 2100 | 14 | 7.173 |
| Negative | RP-CCR | Strict arrival | 8860 | 6 | 0.352 |
| Negative | RP-CCR-AXIS | Safety refusal | 1720 | 11 | 6.012 |
| Negative | RPP | Strict arrival | 7500 | 5 | 0.238 |
| Negative | DWA | Safety refusal | 4215 | 6 | 6.063 |
| Negative | MPPI | Bounded nonarrival | 2100 | 13 | 7.154 |

| Phase | Baseline | Full RP-CCR arrival difference | Full RP-CCR distance reduction (m) |
|---|---|---:|---:|
| Positive | RPP | +0 | -0.010 |
| Positive | DWA | +0 | +0.025 |
| Positive | MPPI | +0 | +1.157 |
| Negative | RPP | +0 | -0.114 |
| Negative | DWA | +1 | +5.711 |
| Negative | MPPI | +1 | +6.802 |

The positive phase shares 6,115 exact native samples. Controls agreed over the common tape. Full and axis-only made 10 and 10 calls and expanded 649 and 649 nodes.

The negative phase shares 3,880 exact native samples. The first differing control was at step 3,881. Full and axis-only made 6 and 11 calls and expanded 284 and 707 nodes.
At step 3,800, the same 160-step request was admitted by full history at 0.305151 m and refused by the axis-only arm at 0.221693 m.

[Verified north offset ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2748-north-offset-dynamic-paired-transfer-summary-20261206)

A positive arrival difference favors full RP-CCR in the measured phase. A positive distance reduction puts full RP-CCR closer to the goal at termination. Each pair of phases belongs to one layout. These comparisons report the registered configurations in the measured layouts.
