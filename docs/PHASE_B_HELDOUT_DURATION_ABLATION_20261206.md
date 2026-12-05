# Forecast density and action duration on the joint B crossing

The −0.30 m crossing-position shift and +4 s phase shift used seed 10060104.
All three arms began at the same full state and first lidar packet. They
shared the observation policy, short-action rules, actuator limits and
original forecast and physical clearance gates. Each completed a 2,200-step
stop, exact native replay and both independent audits.

| Forecast | Long action rule | Outcome | Physical steps | Final goal distance (m) | Actual minimum clearance (m) |
| --- | --- | --- | ---: | ---: | ---: |
| Broad | Fixed 2,100 steps | Safety refusal | 5,195 | 2.341288 | 0.262244 |
| Dense causal history | Fixed 2,100 steps | Safe stop short of goal | 7,345 | 0.705132 | 0.262244 |
| Dense causal history | Goal-aware, selected 2,600 steps | Arrival | 7,845 | 0.308560 | 0.262244 |

At native step 3,045, forecasting alone changed the admission of the same
2,100-step action. The lower bound rose from 0.232092 to 0.287987 m against
the unchanged 0.243534 m threshold. The two fixed-duration runs share 3,045
exact native steps through the forecast intervention. [Factorial certificate readback](https://github.com/frank8763/phase-/releases/tag/phase-v2434-b-factorial-certificate-readout-20261206)

The two dense-history runs share 5,145 native steps of full state, controls,
contacts and lidar before the fixed arm begins to brake. The goal-aware
arm continued for another 500 steps before its complete brake. The two
actual terminal distances differed by 0.396572 m, crossing the 0.45 m
arrival criterion with heading and terminal speed also passing. The
fixed-duration arm had no actor-forecast coverage excess and a minimum
realized reserve of 0.093736 m. [Paired physical readback](https://github.com/frank8763/phase-/releases/tag/phase-v2435-b-heldout-fixed-ablation-comparison-20261206)

At the +0.30 m/−4 s crossing the certificate screen gave both dense
rules the same 2,100-step action at step 3,875. The archived goal-aware
run arrived. Broad forecasting with the goal-aware action bank admitted
zero of the checked roots across both shifts. The screened policies
add no physical attempts to those conditions. These results support
the two mechanism effects in a declared periodic motion class. They
do not establish a general ranking of the full navigation algorithms
or success on the A crossings. Formal comparison counts are unchanged.
