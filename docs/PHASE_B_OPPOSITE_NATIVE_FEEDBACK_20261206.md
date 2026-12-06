# Matched dynamic feedback at the opposite B perturbation

The registered B condition shifted the actor position by +0.30 m and its phase by −4 s, with noisy-lidar seed 10060104. The archived dense causal controller and live RPP, DWA and MPPI arms used the same measured prefix and causal trigger. The live arms issued native commands every five steps and could refresh their causal forecast once, at the first refusal by the common safety gate. The dense comparator committed to 2,100 forward steps and retained the same complete 2,200-step brake.

| Arm | Whole outcome | Measured common prefix | Normal steps after prefix | Total vehicle steps | Terminal distance (m) | Heading error (rad) | Minimum clearance (m) | Release ID |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Dense causal commitment | Arrival | 3,875 | 2,100 | 8,175 | 0.103309 | 0.004040 | 0.261006 | 470652603 |
| RPP | Safety refusal | 3875 | 20 | 6,095 | 1.721200 | 0.013123 | 0.261006 | 470791136 |
| DWA | Safety refusal | 3875 | 125 | 6,200 | 1.727319 | 0.029149 | 0.261006 | 470792207 |
| MPPI | Safety refusal | 3875 | 80 | 6,155 | 1.724192 | 0.009190 | 0.261006 | 470793267 |

| Arm | First live refresh step | Actor bound before (m) | Actor bound after (m) | Refresh decision | Final termination |
| --- | ---: | ---: | ---: | --- | --- |
| RPP | 3,895 | 0.240940 | 0.240940 | refused | B_NATIVE_COMMON_GATE_REFUSED |
| DWA | 3,995 | 0.243524 | 0.244390 | admitted | B_NATIVE_COMMON_GATE_REFUSED |
| MPPI | 3,950 | 0.242094 | 0.243652 | admitted | B_NATIVE_COMMON_GATE_REFUSED |

The entry proof for the shared hold and each analytic first action is in Release 470789781. Each classifiable physical outcome required the complete brake, zero bad contacts, numerical replay and independent physical, causal and prefix audits. Both the actor position and phase differ from the original B study, and the comparator uses a different commitment policy from the live native feedback arms. The results describe this single development condition and do not estimate a success rate over independent maps or attribute the difference to an individual algorithm component. No formal assignment was added.
