# Prospective delayed-observation arm at a matched A1 decision pose

V2464 assigned one delayed 1,000-step control with a fixed heading
correction. Its original prediction gates and the 40-second matched
pose screen passed. Run only this new physical arm. Use the already
verified V2450 +1-second active arm with seed 10060106 as the
comparator. It used 250 early observation steps and 750 late steps.
The new arm holds initially, uses the fixed delayed 1,000-step
control at 27.5 seconds and makes one 3,400-step candidate decision
at the shared 40-second clock. The follow-up isolates early sensor
placement subject to the actual decision poses matching.

Freeze the measured reset, first packet, task and full fixed control
before starting the isolated process. The new arm independently
measures its first packet and uses only current and prior
measurements at every gate. Continue only within the live full
prediction certificates, and on refusal complete the currently
retained 2,200-step brake. Record all original fields and apply
exact replay, physical and causal audits. Verify common actual
entry and pose-match error after the run. Marks for the match are
0.04 m and 0.035 rad, with all original safety thresholds retained.
An actual pose mismatch limits interpretation and never changes the
physical endpoint. No source or control from the active arm is
supplied to the online planner. No second execution of any arm.

One bounded CPU2 run up to 720 seconds, under both original locks
and isolation. CPU5 handles actual Git and independent Release byte
readback and exact transport cleanup. At most 35 minutes and 2 GiB
temporary output. New formal assignments zero. Stage, hardware and
training are outside scope.
