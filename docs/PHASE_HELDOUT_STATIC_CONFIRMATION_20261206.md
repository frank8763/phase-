# Phase static confirmation on two registered layouts

The registry covers two changed layouts and four methods. The north opening produced no qualified route in the frozen work bound. The south layout had a geometry-qualified route and a separately audited physical reference. The eight assignments stay in the ledger.

| Method | Strict arrival | Safety refusal | Other nonarrival | Technical censor | Unexecuted |
| --- | ---: | ---: | ---: | ---: | ---: |
| RP-CCR | 0 | 1 | 0 | 0 | 1 |
| RPP | 0 | 1 | 0 | 0 | 1 |
| DWA | 0 | 1 | 0 | 0 | 1 |
| MPPI | 0 | 1 | 0 | 0 | 1 |

| Layout | Method | Outcome | Native steps | Final range (m) | Minimum clearance (m) | Release |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| north_offset_gate | RP-CCR | unexecuted | — | — | — | — |
| north_offset_gate | RPP | unexecuted | — | — | — | — |
| north_offset_gate | DWA | unexecuted | — | — | — | — |
| north_offset_gate | MPPI | unexecuted | — | — | — | — |
| south_offset_gate | RP-CCR | safety refusal | 6245 | 4.703480 | 0.273738 | 470820659 |
| south_offset_gate | RPP | safety refusal | 5510 | 4.656247 | 0.305897 | 470821590 |
| south_offset_gate | DWA | safety refusal | 16500 | 0.435120 | 0.270731 | 470823817 |
| south_offset_gate | MPPI | safety refusal | 6860 | 4.697940 | 0.273634 | 470824899 |

Each valid method result uses the same public layout, paired initial model and state, first noisy lidar packet, command domain, physical horizon, full brake and independent audits. Controller-specific solver work remains visible in the native traces. The independent paired sample count is given by the genuinely completed maps. The available map count supports descriptive comparisons; cross-layout uncertainty remains open.
