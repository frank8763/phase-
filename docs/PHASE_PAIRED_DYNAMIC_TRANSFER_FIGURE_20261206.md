# Matched dynamic B transfer

![Terminal distances for four measured B crossing pairs](figures/phase_paired_dynamic_transfer_20261206.png)

Each row is a fixed pair with common full initial state and noise seed. The benchmark defines arrival by terminal range, yaw and measured speed. Every dense goal-aware arm reached that full condition, and every original broad fixed-duration arm safely stopped outside it. All eight trajectories include complete 2,200-step stopping, exact replay and independent safety and causal audits. The first two rows vary position and the last two vary position and phase with a fresh measurement seed. These are development cases under the declared periodic B actor class.

The shared exact prefixes in top-to-bottom order were 3,475, 3,465, 3,045 and 3,875 physical steps. The three-arm comparison at the original negative shift further isolates duration from forecast sampling. Formal experiment counts and overall algorithm superiority remain open.

[Joint transfer evidence](PHASE_JOINT_CROSSING_AND_REFERENCE_DIAGNOSIS_20261206.md) · [Matched duration ablation](PHASE_STATIC_SUPERVISOR_AND_DYNAMIC_ABLATION_VERIFIED_20261206.md)
