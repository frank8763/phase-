# Staggered static forward-continuation comparison

All four measured branches share the exact initial 3,410-step state and actuator prefix.
The transition screen used the same observed standstill, full braking and clearance rules at each method's reverse stop.
The following physical endpoints use the common strict goal pose and complete final brake.

| Method | Measured disposition | Reverse-stop goal distance (m) | Final goal distance (m) | Final heading error (rad) | Exact replay steps |
|---|---|---:|---:|---:|---:|
| RP-CCR | Strict arrival | 7.440 | 0.158 | 0.088 | 21,045 |
| RPP | Safety refusal | 7.590 | 7.005 | 0.521 | 9,185 |
| DWA | Bounded nonarrival | 7.307 | 7.252 | 0.307 | 10,370 |
| MPPI | Safety refusal | 7.557 | 6.966 | 0.088 | 17,735 |

RPP and budgeted MPPI stopped on their retained brake when no forward candidate passed the common predictor.
Signed-sampler DWA stopped after returning a reverse command in the forward leg.
RP-CCR used a route-priority proposal, independent common-allocator verification and the shared terminal correction.
MPPI used at most twelve fresh proposals per decision. The three baseline continuations reproduced their archived reverse prefixes.
The results are descriptive for one conditional development layout and do not add formal assignments.

All four records passed full exact replay, independent physical and causal audits, and direct remote readback.

- [RP-CCR physical archive](https://github.com/frank8763/phase-/releases/tag/phase-v2658-staggered-rpccr-terminal-physical-rpccr-physical-20261206)
- [RPP physical archive](https://github.com/frank8763/phase-/releases/tag/phase-v2662-staggered-matched-forward-continuation-rpp-physical-20261206)
- [DWA physical archive](https://github.com/frank8763/phase-/releases/tag/phase-v2662-staggered-matched-forward-continuation-dwa-signed-physical-20261206)
- [MPPI physical archive](https://github.com/frank8763/phase-/releases/tag/phase-v2662-staggered-matched-forward-continuation-mppi-physical-20261206)

![Measured paths and stopping distances](../runs/v2665_staggered_equal_shift_paper/drive/STAGGERED_CONDITIONAL_SHIFT.svg)
