# Search the staggered route with the full braking transition

Run one saved-state native RP-CCR search from the measured 3,410-step root.
Use the prior signed public route priority and the original 60 s and
300,000-expansion caps. Search with the registered common steering bound
from the outset. Model each gear transition with a 2,200-step brake inside
the search, so that the next edge starts at its predicted settled state.
In this static experiment only, remove redundant stationary wait edges
once speed, yaw rate and rear targets are already settled. Keep the common
static prediction floor including its 0.002 m geometry reserve. Require the
unchanged distance and yaw window after the full terminal brake. Preserve
the optimizer's original stricter positional prediction allowance.

Reconstruct all action and actuator states independently using the existing
Python common brake gate and exact measured root. Require every motion
segment and its full brake to pass before booking any physical continuation.
Record the original 200-step planner result and the rejected post-projection
profile as distinct evidence. This wave has zero added physical or replay
steps. CPU2 isolated, dual-locked execution up to 300 seconds including build.
CPU5 actual Git and independent Release readback up to 1,500 seconds.

V2649 built the exact search binary, then rejected a Python list at
the ndarray ABI boundary before native search. V2650 converts the saved
state to a contiguous float64 vector before entry. The C++ generation and
all substantive search settings are byte-identical to V2649.
