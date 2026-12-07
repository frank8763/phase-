# V2852: new confirmation design, offline only

The user's 7 December instruction authorizes a redesigned executable plan and
estimates, and explicitly withholds vehicle execution. This package must not
construct a model, call a controller, replay physics, or create a vehicle
QUEUE.once. CPU2 stays idle. CPU4 may evaluate pure geometry; CPU6 may calculate
exact binomial sensitivity; CPU5 binds files and transports the small package.
No Stage access. Each offline command is bounded to 600 seconds; each archive
operation to 600 seconds. Maximum new retained preparation data: 16 MiB.

V2850's six maps and 96 unexecuted slots are immutable. V2851's rejection and
source/path audit are historical inputs. V2852 is a new design, not a repaired
result or substituted member of that old denominator. No old task counts are
pooled with the new design.

## Design and freeze sequence

Generate 48 separately seeded layouts: 8 development (2 per family), 40
confirmation (10 per family). Four generator strata are horizontal opening,
horizontal approach, vertical opening and vertical approach. Maps, endpoints,
actor positions, and shapes vary by independent seed; rotations, mirror copies,
phase rows and repeats do not count as independent layouts. Independence is
conditional on this declared generator and fixed background map. It is not
evidence of 40 unrelated building types or unrestricted map generalization.

Each layout has one fixed start/goal pose pair, one actor-off static task, and
two opposite actor-phase dynamic tasks. Four methods (RP-CCR, RPP, DWA, MPPI)
receive all three tasks. Axis-only RP-CCR receives both dynamic phases, for
mechanism analysis only. Thus there are 144 tasks and 672 assignments: 112
development and 560 held-out. Only the 40 held-out layout clusters enter
confirmatory inference. Full RP-CCR results are reused for the ablation pair,
not simulated twice. No navigation is admitted by this package.

Generator bytes, distribution, seed, family, split and geometry rules must be
written and hashed before screening. Screen all fixed candidates once. Keep
failed candidates and their unexecuted assignments. No rejection replacement,
seed search, map edits or optional extension. Any revision is a separate design
before method outcomes; all original inputs and rejected reasons stay visible.

## Geometry and coordinate gates

Task xy and arrival positions denote the vehicle freejoint/body center, as
returned by Vehicle.body(). Rear-axle planner pose is body xy minus
0.30*(cos(yaw), sin(yaw)). A geometric rectangle has half lengths 0.44/0.375 m
centered on the body. G2 checks live articulation and exact model contacts.

The continuous full-period actor sweep must clear static objects, arena
boundaries, the historical junction square [-0.8,0.8]^2 and the entire
registered opening over 0.8 m on either side of the partition by at least
0.15 m after subtracting its 0.10 m radius. Both endpoint neighborhoods
(0.10 m position, 0.05 rad heading) must clear static geometry and the
full actor sweep by 0.15 m. This neighborhood is a witness inside the
larger 0.45 m arrival region. The common analytical rear-axle reference uses
cubic smoothstep and a squared sine bend from public geometry. Its exact
nominal body shape must have a conservative continuous static clearance of
at least 0.26 m, and the rear-axle curvature must be at most 1/1.32. The
2,001 poses are bracketed by an analytic bound on translation and rotation
between samples. G2 still needs to check the plant and braking contract.

## Fairness and inference

See FAIR_COMPARISON.md, ANALYSIS_PLAN.json and CPU_BATCH_PLAN.json. Common
quantities include plant, map, route, observation laws, raw packet availability,
action domain, decision opportunities, safety floor, full brake and enforced
wall allowance. Keep methods' own proposal logic and registered parameters.
Report actual native calls and computation separately. No equal-FLOP or
real-time claim. Fix adapters and their qualified working parameters before
any held-out controller outcome; no baseline may be an unqualified straw man.

Three primary dynamic contrasts, one per baseline, use paired layout sign
tests with Holm family-wise alpha 0.05, plus layout-level arrival-rate effect
sizes and uncertainty. Static and axis-only results are secondary descriptive
analyses with separate denominators. Preserve all five outcomes. A mean dynamic
arrival gain of 0.15 is the prespecified practical relevance threshold, separate
from a sign test's majority-direction estimand. Power is a sensitivity study,
not a promise: N=40 gives about 82% per-contrast rejection probability at the
conservative first Holm threshold only when ties=25% and P(win | non-tie)=80%.
The probability of rejecting all three contrasts is not established by this.

## Entry, batch closure, and stop

The current package prepares an execution plan and offline checks. All geometry, full
dependency/ELF/model hashes, source readback, native capabilities, sensing,
capture, stopping, replay and independent audit checks must pass. The user's
no-vehicle hold must separately be lifted before CPU2 qualification or batches.
Keep the existing 0.15 m measured and 0.24353421020226934 m prediction floors,
2,200-step full stop, exact full-state/control replay, root/contact/self/causal
audits. A live anomaly stops the batch; ordinary safety refusal/nonarrival is
kept and does not change methods or seeds. Failed technical cases are not
rerun for success. An execution-hold/censor never becomes a geometric rejection.

Archive the small final design package once. Do not chase a self-referential
Release id by rewriting a checkpoint and making recursive closure releases.
The immutable package and separate transport receipt form the evidence pair.
