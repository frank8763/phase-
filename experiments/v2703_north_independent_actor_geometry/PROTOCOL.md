# Independent dynamic geometry on the north shifted-west opening

Use the audited V2675 15,000-step static reference on the east-west
shifted opening layout, with the original 2,200-step stop. This
registration fixes one new crossing y=1.32 m and horizontal motion
centered at x=−1.60 m, using the original actor size and periodic motion
class. Register opposite extrema as the two phases and fixed new lidar
seeds. Keep both phases regardless of results.

On CPU4, evaluate continuous actor sweep clearance to static obstacles
and the protected junction. Check the existing measured static trace
and all initial-hold and stop samples against both actor phases at
integer delays from 0 through 40 seconds. Check timing uncertainty
with the original 0.5 s allowance, native sampling bound and 2 mm
reserve. Hold the 0.15 m physical and 0.24353421020226934 m prediction
thresholds. Report all delays, individual and first shared admissibility
and all failure reasons. Evaluator actor truth is used only for this
geometric feasibility screen. No delay may be supplied to a live method
as actor ground truth. Zero physical simulation, native solver calls,
or formal outcomes. A live wave requires separate qualification.

CPU4 geometry up to 120 s. CPU5 waits for V2702 archival closure and
verifies Git and independent Release within 5,400 s overall. Original
static and dynamic ledgers remain sealed.
