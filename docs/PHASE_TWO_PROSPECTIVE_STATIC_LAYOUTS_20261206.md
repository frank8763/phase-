# Two prospective static system comparisons

Both layouts used the same four configured methods, public geometry, reset state and noisy first lidar within each layout. Each new motion required an independent exact prediction and a full 2,200-step brake. The east map also required two reverse legs and shared measured-stopped cusp transitions. The route-guided RP-CCR method used its archived reverse action encoding on that map.

| Layout | Method | Outcome | Terminal distance (m) | Heading error (rad) | Exact replay steps | Completed brake tails |
|---|---|---|---:|---:|---:|---:|
| North shifted-west opening | RP-CCR | Strict arrival | 0.374 | 0.131 | 11,760 | 1 |
| North shifted-west opening | RPP | Bounded nonarrival | 3.869 | 1.428 | 9,000 | 1 |
| North shifted-west opening | DWA | Bounded nonarrival | 3.162 | 0.229 | 15,460 | 1 |
| North shifted-west opening | MPPI | Bounded nonarrival | 5.789 | 0.304 | 26,160 | 1 |
| East offset approach bar | RP-CCR | Bounded nonarrival | 7.761 | 0.092 | 5,440 | 2 |
| East offset approach bar | RPP | Bounded nonarrival | 7.330 | 0.040 | 3,000 | 1 |
| East offset approach bar | DWA | Bounded nonarrival | 7.306 | 0.200 | 4,300 | 1 |
| East offset approach bar | MPPI | Bounded nonarrival | 8.030 | 0.099 | 14,680 | 2 |

The separately audited east reference reached the goal at 0.298 m. All four method runs stopped without reaching it. RP-CCR and MPPI executed part of the first reverse leg. RPP and DWA stopped during the first forward leg. The favorable north outcome did not replicate on this signed layout. Each layout contributes four new validation slots. The previously locked formal counts and the earlier held-out DWA success remain in the record.

- [North shifted-west opening, RP-CCR archive](https://github.com/frank8763/phase-/releases/tag/phase-v2678-prospective-static-four-methods-rp-ccr-physical-20261206)
- [North shifted-west opening, RPP archive](https://github.com/frank8763/phase-/releases/tag/phase-v2678-prospective-static-four-methods-rpp-physical-20261206)
- [North shifted-west opening, DWA archive](https://github.com/frank8763/phase-/releases/tag/phase-v2678-prospective-static-four-methods-dwa-physical-20261206)
- [North shifted-west opening, MPPI archive](https://github.com/frank8763/phase-/releases/tag/phase-v2678-prospective-static-four-methods-mppi-physical-20261206)
- [East offset approach bar, RP-CCR archive](https://github.com/frank8763/phase-/releases/tag/phase-v2685-east-static-four-methods-rp-ccr-physical-20261206)
- [East offset approach bar, RPP archive](https://github.com/frank8763/phase-/releases/tag/phase-v2685-east-static-four-methods-rpp-physical-20261206)
- [East offset approach bar, DWA archive](https://github.com/frank8763/phase-/releases/tag/phase-v2685-east-static-four-methods-dwa-physical-20261206)
- [East offset approach bar, MPPI archive](https://github.com/frank8763/phase-/releases/tag/phase-v2685-east-static-four-methods-mppi-physical-20261206)
