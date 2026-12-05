# V2282 RPP and MPPI development continuation

RPP uses Phase CPU2 and MPPI uses Phase CPU3. RP-CCR and DWA continue on
CPU0 and CPU1. CPU siblings 16–19 are outside these worker affinities. The
workers enter the existing Phase-only mount and network namespace through
`run_phase.sh`. Each lane has one worker and a fixed queue.

Both lanes use the matching V2282 task registry in order, omitting
`common_01` and `common_09` because both have prior long-horizon evidence.
The queue begins at `common_02`. These are exposed development tasks.
The existing RPP and MPPI adapters use the registered public static grid and
straight-line route in this runner. This scope measures finite-horizon
behavior and failure stages under the adapted interfaces.

Each task has up to 6,000 native control steps, a 2,200-step stop and a
900-second wall limit including replay and audit. The lane ends at its
first safety event, runtime failure, missing evidence, or task-binding
mismatch. No automatic retries. A safety termination retains the native
failure snapshot when the runner writes one. Complete task records require
the original safety contract, exact replay and the independent report.
Results stay outside the V2281 formal denominator and the original V2282
two-method table.
