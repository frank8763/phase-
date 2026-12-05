# RPP common_02 closed-loop development result

The tests used the same exposed common_02 task, the same previously
certified 8.640 m public route and the original 0.15 m plant clearance floor.
V2285 added a bounded brake and fresh-observation response to the original
predicted-collision refusal. V2286 also stopped replacing the controller's
internal plan on every identical input.

| Diagnostic | Integrated steps | Stop steps | Exact replay | Terminal distance | Outcome |
| --- | ---: | ---: | --- | ---: | --- |
| V2282 original bridge | 26,200 | 2,200 | 26,200 | 5.189 m | Horizon, no arrival |
| V2283 correct registered table | 240 | 0 | 240 | 7.792 m | Predicted-collision refusal |
| V2285 brake and reobserve | 3,765 | 0 | 3,765 | 4.761 m | Reverse-output contract refusal |
| V2286 retain unchanged plan | 7,965 | 2,200 | 7,965 | 3.258 m | Bounded stop after persistent refusals |

V2285 resumed three times after braking and receiving a fresh in-domain
command. The forward gate blocked a reverse request at tick 3,765 before
it reached the plant. At that pose the nearest route sample was 3.560 m
along the route, beyond the 3 m local search from the repeatedly reset
origin. The fixed comparison from tick 680 matched 617 original replies.
On the next request the original gave [-0.100, -0.0223421], and retaining
path progress gave [+0.100, -0.0127513] with the same pose and costmap.

V2286 completed 5,765 normal native steps, including 275 braking steps,
and then the full 2,200-step stop. It recorded 36 predicted-collision
refusals and three resumes. Both the original independent record audit and
the separate braking decision audit passed. State, control, mocap and
contact replay matched exactly. Minimum measured clearance was 0.246527 m,
with zero bad contacts. Final speed was 0.000001734 m/s and final heading
error was 0.08539 rad. At the terminal stop it remained outside the 0.45 m
position endpoint.

At the final refusal frame, native tick 5,760, the actual rear axle was
0.0424 m from the route sample at 5.360 m. A fresh handle reproduced the
refusal with the complete route or a suffix beginning near the measured
state, and with the measured scan, raw offline simulator rays, or only the
known public map. The final refusal therefore persists without sensor noise
or a stale route prefix in those tests. The original predicted-collision
check and actual vehicle clearance were measured at different scopes. The
test does not isolate a single offending predicted pose or cell.

The originally settled 60-second V2282 RP-CCR/DWA cohort has seven matched
complete pairs of 12. RP-CCR completed seven physical diagnostics and DWA
completed 12. Neither arrived. The horizon bound and two-way scope preclude
using this as a four-way arrival comparison. The registered V2281 formal
counts retain their original scope. The RPP/MPPI sensor-front-end audit
matched the rear-axle state, footprint, raw cells and inflated cells on 48
real saved requests. This establishes input equivalence for those requests.
An MPPI drive on the repaired shared route has not been executed.

The V2289 saved-frame MPPI component returned [0.00931034, 0.0000690053]
at the original start. At tick 5,760 on the same measured costmap and nearby
route suffix, it refused with EXECUTABLE_FILTERED_TRAJECTORY_COLLISION.
Two component requests were attempted and neither moved a vehicle.
