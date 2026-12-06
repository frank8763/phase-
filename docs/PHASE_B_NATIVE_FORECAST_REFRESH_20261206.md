# Forecast freshness at the B native-feedback refusal

The first B native-feedback study used a fixed causal envelope from the measured 3,045-step root. A controlled saved-input diagnostic holds each refused command and its 2,200-step brake fixed, and updates only the actor envelope using additional noisy lidar available at that exact physical refusal. Forecast coverage is checked against the retained actor witness.

| Method | Added actual packets | Retained actor bound (m) | Updated actor bound (m) | Updated full-stop gate |
| --- | ---: | ---: | ---: | --- |
| RPP | 8 | 0.239255 | 0.236568 | refused |
| DWA | 17 | 0.240479 | 0.243716 | admitted |
| MPPI | 17 | 0.243450 | 0.246753 | admitted |

The live follow-up ran DWA and MPPI prospectively and allowed exactly one forecast refresh, at the first live common-gate refusal. The sensing timing, controllers, original time budget, state domain, command domain and full stopping requirements were preserved.

| Method | Original audited physical result | Refreshed physical result | Actual steps after the shared prefix | Terminal distance (m) | Live refresh |
| --- | --- | --- | ---: | ---: | --- |
| DWA | safety refusal | safety refusal | 90 | 2.317528 | admitted at 3,130 |
| MPPI | safety refusal | safety refusal | 95 | 2.319593 | admitted at 3,135 |

The original fixed-envelope B feedback assignments retain their recorder-clock technical censors alongside the independently recovered physical classifications. A refresh decision alone establishes local admissibility. The audited terminal rows specify the realized whole-run outcomes. The B setting and these follow-ups are development evidence. Formal assignment counts are unchanged.
