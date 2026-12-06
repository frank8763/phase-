# Separate motion and braking budgets for the east signed reference

The archived V2674 east reference exhausted its 13,000 available
motion steps when five fixed brake tails occupied 11,000 of the
24,000 combined steps. Its first four legs passed and its last
segment remained 2.141 m from the goal. Keep that refusal and the
V2675 unexecuted physical slot.

Reconstruct the identical measured zero state, seed, public map,
five signed legs and frozen control parameters. Reproduce the
24,000-step modeled result exactly. Then change only the accounting
limit to the same 24,000 motion steps allowed in the paired method
comparisons plus all five unchanged 2,200-step brake tails, with a
fixed total cap of 35,000. Require the original static prediction
floor, complete gear stops, legality and strict stopped pose. Save
the exact modeled schedule only if all original gates pass. This is
an explicit reference-only development change. No prior scope or
physical trial is reopened. No new vehicle steps or formal outcomes.

CPU2 isolated dual locked at most 900 s, after V2678 closes. CPU5
dispatch and independent Git and Release readback up to 16,200 s.
Any later physical reference needs a distinct registered scope and
fresh motion-and-brake checks from the measured state.
