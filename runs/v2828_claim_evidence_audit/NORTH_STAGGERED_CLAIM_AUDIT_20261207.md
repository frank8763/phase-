# North staggered claim audit

This is a zero-integral audit of the locked V2814 and V2827 records. It
does not add a trial, native proposal, solver call, replay step or formal
assignment.

| Evidence unit | Closed denominator | Strict arrivals | Safety refusals | Bounded nonarrivals | Technical censors | Unexecuted |
|---|---:|---:|---:|---:|---:|---:|
| V2814 static four-method layout | 4 | 1 | 1 | 2 | 0 | 0 |
| V2827 dynamic four-method slots | 8 | 1 | 3 | 4 | 0 | 0 |
| V2827 joined ledger including two axis-only arms | 10 | 2 | 4 | 4 | 0 | 0 |

The observed registered outcomes support a phase-specific description. On
the north staggered dynamic layout, RP-CCR was the only strict arrival in
the negative actor phase, while all four baseline slots were non-arrivals
there. The positive phase had no strict arrival. This is one geometry with
two actor phases and is reported as a development comparison.

The equal-budget forecast ablation supports a mechanism observation on
matched histories. The full and axis-only arms shared 3,290 and 3,275
exact vehicle-prefix steps in the positive and negative phases. They
matched 91 and 13 candidate inputs. The full bound was higher for 45 and
7 matched requests, and each phase contained one matched admission
difference. Strict-arrival differences were zero in both phases. This
supports phase-specific admission evidence, not a measured whole-task
success advantage.

The paper must keep the following claims out of scope. These records do
not establish population-level algorithm superiority, unseen-layout or
unseen-actor generalization, equal realized compute, real-time performance,
hardware performance, or superiority of unmodified published
implementations. Native frontends, query schedules and realized solver
workloads remain disclosed per arm. The original V2824 technical censor
and its nine unexecuted slots remain in the historical ledger even though
V2825 and V2826 supply the derived ten-slot readout.
