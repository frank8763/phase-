# V2850 independent confirmation registration

This package registers a prospective confirmation study. It does not start
navigation, create a queue claim, or add a vehicle result. The earlier V2814,
V2824–V2827, V2829, V2834, and V2849 scopes remain sealed with their original
denominators and outcomes.

## Registered set

The set contains six new layouts, two start-goal pairs per layout, and two
opposite actor phases per pair. This gives 24 task identities. Each task is
assigned to RP-CCR, RPP, DWA, and MPPI, giving 96 method assignments. C01–C03
are the development split and C04–C06 are the held-out split. The split is
fixed before any navigation. A layout is the natural generalization unit.

The six maps, pair poses, actor parameters, sensor seeds, task IDs, and method
orders are recorded in `REGISTRATION.json` and `TASKS.json`. `ASSIGNMENTS.json`
contains the complete 96-slot ledger. Geometry screening may reject a layout,
but it may not replace it, move it between splits, or use a controller outcome
to select it.

## Fair comparison contract

All four methods receive the same task, vehicle model, map visibility, causal
sensor stream, action bounds, actuator limits, prediction threshold, physical
clearance threshold, decision opportunities, and terminal test. Every arm
uses the complete 2,200-native-step brake. The prediction floor is
0.24353421020226934 m and the measured physical floor is 0.15 m. Full-state,
control, contact, self, root, actuator, sensor-causality, and independent
replay audits are mandatory.

The equalized budget is information, safety, vehicle, stop, decision, and
per-decision wall time. Native proposal counts and internal work are retained
per method. The study does not assume equal computational cost or real-time
performance. Method source, dependencies, parameters, and entry points are
read back and frozen at G1 before any task is run.

The primary endpoint is audited strict stopped arrival. Each assignment is
classified as `strict_arrival`, `safety_refusal`, `bounded_nonarrival`,
`technical_censor`, or `unexecuted`. Safety refusals and bounded nonarrivals
remain valid observed outcomes. Technical censors remain in the denominator
and are reported separately. Unexecuted slots are never filled by retries.

## Gates and execution order

G1 freezes method and dependency identity. G2 verifies the common sensor,
action, safety, complete-brake, capture, replay, and audit contract. G3 freezes
the task order, development/held-out split, stopping rules, and analysis plan.
No `QUEUE.once` is created before G1–G3 pass and the user authorizes the
execution wave.

CPU4 first screens all six fixed geometries. This screen produces zero vehicle
steps. CPU2 then runs one Phase vehicle child at a time under both Phase locks.
CPU5 owns dispatch, ownership, source and remote readback. CPU6 prepares a
blind ledger and manuscript material. CPU4, CPU5, and CPU6 may work while
CPU2 is busy when their inputs are already frozen. Stage files, processes,
models, outputs, APIs, and CPUs are excluded from every Phase command.

The execution order is GEO, G1/G2, D1, D2, H1, H2, and CLOSE. D1 and D2 run
the 12 development tasks. H1 and H2 run the 12 held-out tasks. Within each
task, the method order is the deterministic cyclic order recorded in the
assignment ledger. The order is balanced across tasks and is never changed
after an outcome is observed.

Each vehicle assignment has a 2,400-second hard wall limit and a 24,000-native
motion limit. A source, model, sensor, state, control, replay, contact,
ownership, or integrity anomaly stops the current batch. Remaining slots keep
the `unexecuted` state. A safety refusal, bounded nonarrival, or technical
censor does not trigger a result-dependent retry or method change.

After each batch CPU5 verifies terminal state, ownership, source hashes, Git,
and the independent Release. A transport copy is deleted only after its bytes
and every Release member have been read back. The final analysis reports all
96 assignments, layout-clustered paired differences on the held-out split,
and the full outcome ledger. It does not infer overall superiority,
unseen-layout generalization, equal computation, real-time performance, or
hardware performance from the development split or from partial completion.

## Completion estimate

Geometry and protocol gates take about 0.5–1 day. G1/G2 takes 0.5–1 day.
The serial CPU2 development and held-out batches take about 2–4 days when
the source and audit chain is healthy. Remote readback, blind analysis, and
the paper package take another 0.5–1 day. A complete evidence package is
therefore expected in roughly 3.5–6 days after G1–G3 begin. Submission-ready
manuscript work is expected within about 1–2 weeks after the confirmation
freeze, subject to author metadata, journal formatting, and any technical
censor or source-recovery failure.

