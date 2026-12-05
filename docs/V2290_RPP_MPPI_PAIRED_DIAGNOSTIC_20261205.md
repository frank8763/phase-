# RPP and MPPI closed-loop development on common_02

The task, model bytes, initial native integration state, actor motion
inputs, initial observation receipt and initial costmap all matched.
Both conditions used the public route, five-step control cadence, the
24,000 normal-step cap and 2,200 native stop steps. Phase CPU2 hosted
the runs serially and Stage resources were outside the scope.

| Controller | Normal steps | Stop steps | Replayed | Final distance | Minimum actual clearance | Position and stop endpoint |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| RPP retained-plan | 5,765 | 2,200 | 7,965 | 3.258 m | 0.247 m | Failed |
| MPPI registered | 24,000 | 2,200 | 26,200 | 4.731 m | 0.215 m | Failed |

Both whole-run audits and both braking audits passed. Replay matched all
recorded qpos, qvel, controls, mocap and contacts exactly. Neither run
had a bad contact. RPP reached its 200-step consecutive recovery limit
and executed the complete stop. MPPI reached the normal-step cap, with
11,115 steps of braking in the normal portion, 2,121 predicted refusals
and 1,178 resumptions. The latter counts describe accepted requests after
a hold, regardless of how much forward progress a request produced.

RPP retained path progress across identical route updates and passed its
prior reverse-request failure frontier. At the final RPP refusal the
same RPP binary still refused with the nearby route suffix and only the
public map. The matched MPPI component also refused on the same measured
costmap and suffix. In the physical MPPI diagnostic the vehicle stayed
near the original approach heading and ceased meaningful progress before
the wall. These are separate local traces, with shared inputs at the
start and different measured inputs after motion diverged.

One exposed pair cannot estimate arrival rates or rank the four candidate
algorithms. A fresh full-horizon comparison requires a public route that
passes the shared footprint and controller feasibility checks, the same
task horizons and endpoint definition for all methods, and separately
reported technical stops. The historical V2281 and V2282 denominators
retain their original definitions.
