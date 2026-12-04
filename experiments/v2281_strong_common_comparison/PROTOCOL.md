# V2281 strong common comparison protocol (draft)

Status: design only; no vehicle task has started.

## Purpose

The historical 120-slot ledger is immutable and remains a descriptive
engineering comparison. This protocol defines a separate, stronger comparison
cohort for claims about relative performance under one declared Phase contract.
Results from this cohort must never be merged into the historical denominator.

## Primary methods

The primary cohort is limited to methods that can share the same vehicle and
observation contract after a real qualification:

- RP-CCR, the study method;
- DWA, the declared Ackermann adaptation;
- RPP, the declared Nav2 tracker adaptation;
- MPPI, the declared Ackermann/coherent adaptation.

TEB and SVG-MPPI may enter only if they independently pass the same
qualification package before the task pool is frozen. PRIEST, SCCR, PSF and
PCBF remain separate applicability/qualification evidence unless a future
protocol supplies their missing vehicle, observation, terminal-model, or
controller-role contracts. A method that fails applicability is reported as
inapplicable or technically censored, never as a zero-success algorithm.

## Task design

Freeze 24 paired tasks before any holdout result is inspected:

- 12 development tasks for interface and parameter-freeze validation;
- 12 held-out tasks for the primary comparison.

Each task fixes the same map, vehicle model, start, goal, actor phase, sensor
seed, public map, causal observation producer, control period, task horizon,
and complete-stop suffix for every method. Development results may not change
the holdout source, thresholds, task order, or method parameters.

The primary unit is the task, paired across methods. Each method receives one
attempt per task. A prior technical failure cannot silently consume or replace
another task. The full denominator includes valid arrivals, valid refusals,
technical/evidence censors, and unexecuted tasks.

## Qualification before registration

For each candidate method, complete and archive, in order:

1. source and dependency identity with real hashes;
2. live measured-state and causal-sensor input receipt;
3. output-domain and actuator mapping checks without clipping or sign repair;
4. one bounded physical capability task with the complete stop suffix;
5. exact own replay and an independent audit.

The capability task is not a formal comparison sample. Failure closes that
method's primary registration and is reported with the precise missing
contract. A software fixture, scalar LP, saved component, or fixed-stop trace
cannot substitute for this package.

## Common acceptance contract

The existing safety and evidence thresholds remain unchanged: full-body
geometry, causal freshness, actuator limits, complete 2,200-native-step stop,
contact/self/root checks, and full-state/control/mocap replay error at most
1e-8. A formal task is complete only when the record, replay, independent
audit, remote block/member/whole/index SHA readback, and exact transport
cleanup all pass.

Record for every attempt:

- strict whole-goal arrival and final stop;
- physical contact, penetration, minimum clearance and first refusal stage;
- valid method refusal versus technical/evidence censor;
- travelled distance, task time, deadlock/recovery count and CPU cost;
- exact model/optimizer work where known, and `unknown` otherwise.

No safety threshold, task geometry, seed, source, or output projection may be
tuned after observing a held-out result. A source, model, state, evidence, or
Stage-isolation anomaly stops that method branch and preserves the denominator.

## Statistical readout

The primary endpoint is strict whole-task arrival on the 12 held-out paired
tasks. Report the complete paired table, rescue/harm counts, exact paired
confidence intervals, and an exact McNemar test only where its assumptions are
met. Report refusal and censoring separately. Secondary endpoints are minimum
clearance, task time, distance, deadlock count and measured CPU cost; do not
condition these summaries only on successful runs. No equal-total-work,
real-time, hardware, or generalization claim is permitted unless separately
measured.

## Resource and isolation bounds

The cohort is finite and bounded; it is not an overnight or unbounded run.
Use one Phase CPU lane per registered method plus a separate supervisor/I/O
lane, with Stage hidden and untouched. Every task has a fixed wall-clock and
native-step cap. There is no automatic renewal, retry, seed shopping, or
qualification reuse from an expired window.

## Paper decision gate

If at least two methods pass the same qualification and the held-out records
are complete, the new cohort can support a cautious paired comparison. If only
RP-CCR passes, the paper must remain a method-and-boundary study with
descriptive baseline evidence. Either outcome is scientifically reportable;
the protocol must not be extended until a favorable result appears.

