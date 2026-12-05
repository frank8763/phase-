# V2282 paired long-horizon development protocol

Status: bounded development cohort, authorized by the user after the V2281 horizon pilot.

## Objective

Separate the former 12-step truncation from controller behavior by running RP-CCR
and DWA on the same frozen `common_01` through `common_12` task definitions.
This cohort is a development comparison and does not modify the V2281 formal
48-task denominator.

## Fixed contract

- Same task registry, map, vehicle model, start, goal, phase, seed and causal sensor producer.
- RP-CCR uses the V2281 live bridge with a diagnostic analytical cap of 60 s and 300,000 expansions.
- DWA uses the frozen PythonRobotics reference and V2281 runtime loader.
- Each task has 6,000 normal native steps and the unchanged 2,200-step stop suffix.
- Full records, exact replay, independent audit and remote closure are required.
- Safety thresholds, geometry, actuator limits, goal test and source inputs are unchanged.
- Entry failures, safety failures, technical censors and strict arrivals are recorded separately.

## Resource bounds

RP-CCR runs on CPU0 and DWA on CPU1, one task at a time per lane. Stage remains
hidden. The cohort is finite and has no automatic retry, seed shopping, overnight
continuation or denominator substitution.

## Scientific gate

A paired task is eligible for a later scientific table only when both methods
have complete records, exact replay and independent audit on that task. Any
unpaired or failed task stays a technical diagnostic. No ranking or superiority
claim is allowed until the paired eligible-task table is complete and reviewed.
