# Formal static comparisons on the two held-out registries

The two preregistered layout groups contain 16 assignments. Each actual method comparison pairs the compiled map, native-zero state, initial noisy lidar, control cadence, safety gate, normal execution cap and full braking tail. Separate reference navigation verifies physical route feasibility on admitted layouts.

| Method | Arrival | Safety refusal | Other nonarrival | Technical censor | Unexecuted |
| --- | ---: | ---: | ---: | ---: | ---: |
| RP-CCR | 0 | 2 | 0 | 0 | 2 |
| RPP | 0 | 2 | 0 | 0 | 2 |
| DWA | 1 | 1 | 0 | 0 | 2 |
| MPPI | 0 | 2 | 0 | 0 | 2 |

| Layout | Method | Outcome | Actual steps | End distance (m) | Measured clearance (m) |
| --- | --- | --- | ---: | ---: | ---: |
| north_offset_gate | RP-CCR | unexecuted | — | — | — |
| north_offset_gate | RPP | unexecuted | — | — | — |
| north_offset_gate | DWA | unexecuted | — | — | — |
| north_offset_gate | MPPI | unexecuted | — | — | — |
| south_offset_gate | RP-CCR | safety refusal | 6245 | 4.703480 | 0.273738 |
| south_offset_gate | RPP | safety refusal | 5510 | 4.656247 | 0.305897 |
| south_offset_gate | DWA | safety refusal | 16500 | 0.435120 | 0.270731 |
| south_offset_gate | MPPI | safety refusal | 6860 | 4.697940 | 0.273634 |
| staggered_partition | RP-CCR | unexecuted | — | — | — |
| staggered_partition | RPP | unexecuted | — | — | — |
| staggered_partition | DWA | unexecuted | — | — | — |
| staggered_partition | MPPI | unexecuted | — | — | — |
| vertical_offset_corridor | RP-CCR | safety refusal | 4030 | 6.504903 | 0.266351 |
| vertical_offset_corridor | RPP | safety refusal | 5740 | 4.637062 | 0.302919 |
| vertical_offset_corridor | DWA | strict arrival | 16340 | 0.333790 | 0.305712 |
| vertical_offset_corridor | MPPI | safety refusal | 4275 | 6.597832 | 0.284059 |

| Comparator | Matched physical layouts | RP-CCR strict arrivals minus comparator |
| --- | ---: | ---: |
| RPP | 2 | 0 |
| DWA | 2 | -1 |
| MPPI | 2 | 0 |

Pair counts use genuinely completed layouts and preserve the registered denominators. The maps share the original Phase arena and vehicle family. The evidence allows description of the observed contrasts and leaves broader cross-family uncertainty open.
