# RP-CCR: Measured-State Recovery for Ackermann Navigation under Partial Observation

## Abstract

RP-CCR combines recovery proposals, predictive acceptance checks, certified braking and replanning from measured handoff states for Ackermann navigation under partial observation. In an original locked comparison, RP-CCR completed seven of twelve tasks, recorded two valid refusals and had three technical censors. The five evaluated baseline adaptations recorded no audited arrivals under their registered interfaces. A separate comparison across six development layouts and two moving-obstacle phases per layout recorded strict stopped arrivals of 5/12 for full RP-CCR, 3/12 for axis-only RP-CCR, 3/12 for regulated pure pursuit and 0/12 each for dynamic window approach and model predictive path integral control. Two matched phase pairs contributed the full variant's additional arrivals. In four recorded equal-input admission contrasts, periodic history changed whether the full-brake segment cleared the actor clearance floor. The observations quantify a local mechanism and task completion differences under the tested simulation and adaptation contracts. Transfer to unseen layouts and online timing performance remain open.

**Keywords** Ackermann navigation, partial observation, recovery planning, predictive safety, reproducible evaluation.

## 1. Introduction

Recovery planning needs to account for the vehicle's response and the motion available after a recovery. A vehicle can stop without contact and still have no admissible continuation to its goal. In a narrow passage, even a motion prefix with adequate predicted clearance can be rejected when its ensuing brake approaches a moving obstacle. Evaluating the brake and replanning from the resulting measured state are therefore central to the recovery problem.

RP-CCR generates recovery proposals and tests their predicted motion and retained brake under causal range observations. It uses the measured vehicle state and control memory at each handoff. We evaluate the adapted system on locked tasks, report a separate six-layout development comparison, and isolate how periodic observation history changes the admission of a fixed motion and brake on matched state histories.

## 2. Related work

Dynamic window methods select admissible motion commands [1]. Timed elastic bands optimize trajectories and can distinguish topologies [2]. Regulated pure pursuit follows a reference route [3]. MPPI and SVG-MPPI optimize distributions over sequences [4,5], and PRIEST uses sampling and projection [6]. These methods require different map, path and control interfaces. We compare the declared adaptations within the registered execution contracts.

Predictive safety filters and predictive control barrier functions separate a nominal proposal from its execution checks [7,8]. RP-CCR applies a finite proposal-and-brake check at the current measured state. The forecast ablation keeps the proposal system and its ceilings fixed while changing the representation of the moving obstacle used by the admission check.

## 3. Method

### 3.1 Measured state and causal obstacle forecast

The vehicle is a simulated Ackermann platform. Decisions use the public static geometry, the measured vehicle state, retained actuator and controller memory, and range observations through the current decision. The complete state history, control memory and causal range packets are saved. The simulator's actor truth supplies the scene and the independent coverage audit. After trajectories diverge, each arm receives its own observations under the same registered sensing contract.

The tested moving-obstacle class contains one actor constrained to a registered axis and public strip. The axis forecast bounds positions compatible with the causal measurements and declared motion class. The full forecast intersects that bound with the interval supported by the periodic observation history when available. The axis-only ablation omits that intersection. Both configurations use the same native proposer and work ceilings.

### 3.2 Recovery proposals and retained braking

Candidate sources depend on the registered course and branch. They include direct continuation, a refuge with an onward proposal, and a current-state fallback. The vehicle predictor rolls out each candidate from the measured state using its retained control memory. The supervisor checks command legality and predicted clearance for the proposed motion followed by its full brake. It retains braking authority as a fallback until a newly certified sequence replaces it. After execution, the next decision uses the measured handoff state, including the current input history.

In the six-layout comparison the supervisor first checks a standalone brake. Motion proposals are evaluated using lengths of 2,100, 1,600, 800, 400, 160, 80 or 5 native steps. The limits are 24 decisions and 24,000 new motion steps. Admission requires at least 0.005 m of predicted goal progress, legal actuation and predicted static and actor clearance lower bounds of at least 0.24353421020226934 m for the full motion and 2,200-step brake. For a matched attribution, the movement segment includes the pose at the transition into braking. The braking segment starts at that same pose and covers the full stop. The smaller of the two minima reproduces the complete certificate.

The physical audit uses a 0.15 m measured clearance floor, root and contact checks, actuator and self checks, source traces and full-state and control replay. The independent causal audit reconstructs the decision from the saved observations and verifies actor coverage and the realized physical reserve. The geometric argument for separation is conditional on footprint and obstacle sets enclosing the physical system over the evaluated interval. Unobserved disturbances, execution delay and continuous-time coverage require separate evidence.

## 4. Evaluation design

### 4.1 Registered cohorts and outcomes

The locked common registry contains ten methods and twelve assignments per method. Six methods finished their registered runs, and four methods retain twelve unexecuted slots each. The separate six-layout dynamic comparison has two registered actor phases per layout. Four adapted systems and one forecast ablation each run both phases, giving 60 assignments. The four-method staggered north static run and the earlier 20-assignment recovery-mechanism study have separate denominators. Saved-root prediction diagnostics add no navigation assignments.

The dynamic strict stopped-arrival endpoint requires goal distance at most 0.45 m, heading error at most 0.15 rad, terminal speed at most 0.03 m/s and the required evidence checks. A rejected safety certificate with a verified stop is a safety refusal. A bounded nonarrival can follow an exhausted eligible proposal set. Technical censors capture execution or evidence failures and unexecuted assignments occupy their original registry positions. The earlier common registry uses its own locked outcome definitions.

### 4.2 Pairing and controller adaptation

Each dynamic arm reproduces the same 2,200-step stationary tape for its phase, including measured state, applied controls, contacts and noisy lidar. Within a layout it uses the same public geometry and signed forward route. Actor phases share a layout. Differences are reported within phase and grouped by layout.

The forward baseline gate accepts finite replies with a successful native status and commands within the registered forward domain. DWA uses a pinned PythonRobotics adapter, and RPP and MPPI use declared Nav2 adapters. RPP and DWA query once per decision, MPPI can query up to twelve times, and the RP-CCR variants share their native proposer and ceilings. Model cost and elapsed time per query remain unmeasured. The locked common cohort also includes the declared TEB and SVG-MPPI integrations. Per-method identities, configurations, work counts and source receipts are provided in the full evidence manuscript and supplementary records.

### 4.3 Prospective confirmation

The V2852 protocol registers eight development and forty held-out layouts across four prespecified strata. Each layout has a static task and two dynamic phases. The protocol gives all four methods the same measured reset, public geometry and reference route, causal sensing contract, admissible command set and safety filter. A decision has a 60 s total budget. The protocol requires a predicted clearance of at least 0.24353421020226934 m, a measured clearance of at least 0.15 m, a full 2,200-step brake, exact state and control replay, and independent audits. The registration contains 112 development assignments, 160 held-out static assignments, 320 held-out primary dynamic assignments and 80 held-out axis-only assignments. The held-out assignments remain sealed during development. [Registered confirmation protocol](CONFIRMATION_PLAN_V2852_20261207.md)

The public capability checks completed all 18 registered method and fixture combinations. Each qualified tape includes the stationary prefix, a certified forward segment and the full brake. The tapes replayed exactly, with zero adverse contacts and a minimum measured clearance of 0.666374 m. The D301 full and axis-only RP-CCR arms used the same measured input and applied the same 800-step forward command. Their dynamic clearance lower bound was 0.867515 m under both forecasts. These checks establish adapter execution and audit coverage on the public fixtures.

The primary endpoint is audited strict stopped arrival in the two dynamic phases. We will average each method's two phase outcomes within each layout and compare RP-CCR against RPP, DWA and MPPI. Two-sided exact sign tests assess the directions of the paired layout differences, with Holm adjustment across the three contrasts. The mean difference includes ties. Confidence intervals use 20,000 stratified layout resamples shared across the three contrasts. An unexecuted or technically censored primary assignment suppresses the entire test family. In that case, the report gives descriptive estimates for complete layout pairs and bounds for the mean over all forty registered layouts. [Frozen analysis and rehearsal](CONFIRMATION_ANALYSIS_REHEARSAL_V2856.md)

## 5. Results

### 5.1 Locked common registry

Table 1 retains all 120 slots. The seven qualified RP-CCR arrivals span the three registered courses. The technical and unexecuted counts remain visible. An observed arrival count applies to each adapter in its evaluated contract.

| Method | Registered | Audited arrival | Valid finite refusal | Technical censor | Unexecuted |
|---|---:|---:|---:|---:|---:|
| RP-CCR | 12 | 7 | 2 | 3 | 0 |
| DWA | 12 | 0 | 10 | 2 | 0 |
| TEB | 12 | 0 | 10 | 2 | 0 |
| RPP | 12 | 0 | 9 | 3 | 0 |
| MPPI | 12 | 0 | 11 | 1 | 0 |
| SVG-MPPI | 12 | 0 | 11 | 1 | 0 |
| SCCR | 12 | — | — | — | 12 |
| PRIEST | 12 | — | — | — | 12 |
| PSF | 12 | — | — | — | 12 |
| PCBF | 12 | — | — | — | 12 |
| Total | 120 | 7 | 53 | 12 | 48 |

The earlier continuation and time-selection mechanism study contains eight registered two-arm task pairs, with two qualified whole completions per arm. Inactive and incomplete branches remain in that ledger. Eight of sixteen assignments executed in the separate held-out static registry. DWA recorded the sole strict arrival. The remaining eight slots stay in the unexecuted category. [Full cohort accounting](MANUSCRIPT.md#61-common-comparison-snapshot) · [Held-out static ledger](../../PHASE_COMBINED_HELDOUT_STATIC_20261206.md)

### 5.2 Six-layout dynamic development results

Eleven of the 60 assignments produced strict stopped arrivals. Thirty-seven ended in safety refusal and twelve in bounded nonarrival. All registered assignments in this derived accounting were executed and interpretable. The original staggered-north technical censor remains visible in the source lineage alongside the audit-only recovery and the original unused slots subsequently executed.

| Method | Registered | Strict stopped arrival | Safety refusal | Bounded nonarrival | Technical censor | Unexecuted |
|---|---:|---:|---:|---:|---:|---:|
| RP-CCR | 12 | 5 | 7 | 0 | 0 | 0 |
| Axis-only RP-CCR | 12 | 3 | 9 | 0 | 0 | 0 |
| RPP | 12 | 3 | 7 | 2 | 0 | 0 |
| DWA | 12 | 0 | 9 | 3 | 0 | 0 |
| MPPI | 12 | 0 | 5 | 7 | 0 | 0 |
| Total | 60 | 11 | 37 | 12 | 0 | 0 |

![Strict arrivals and terminal dispositions by method and phase](figures/dynamic_matched_phase_dispositions.svg)

**Figure 1.** Each row corresponds to one registered phase and each pair of rows shares one layout. The cells record strict stopped arrival, safety refusal or bounded nonarrival. The two extra full-versus-axis arrivals occur in the shifted-west north layout's east phase and the north offset layout's negative phase. RPP also arrived in the latter phase. The other ten ablation pairs have the same strict arrival status.

In the twelve bounded nonarrivals, the terminal direction and command checks left no motion certificate to evaluate. Nine arms returned zero commands, two returned reverse commands outside the common forward domain and one returned nonzero status without a command. Of eight safety refusals at a standalone brake, seven had an actor clearance bound below the threshold and one had a static bound below it. For the other 29 refusals, the 221 progress-bearing terminal certificates met the static and legality checks and fell below the actor clearance floor over the joint motion-and-brake interval. [Dispositions and source ledgers](DYNAMIC_METHOD_DISPOSITIONS_20261207.md) · [Terminal replies](DYNAMIC_TERMINATION_EVIDENCE_20261207.md) · [Refusal certificates](DYNAMIC_REFUSAL_GATE_EVIDENCE_20261207.md)

### 5.3 Matched moving-obstacle forecast effects

The four archived same-input decision pairs below use the same candidate and reproduce its vehicle pose and control hashes in both forecasts. In every pair both motion bounds met the original actor floor. During the 2,200-step brake, the full bound cleared the floor and the axis-only bound fell below it. The original measured outcomes remain attached to their phases.

| Layout and actor phase | Decision step | Motion steps | Motion bound, full / axis (m) | Brake bound, full / axis (m) | Original outcomes, full / axis |
|---|---:|---:|---|---|---|
| [Shifted-west north, east](https://github.com/frank8763/phase-/releases/tag/phase-v2847-shifted-west-arrival-segments-segments-20261206) | 4,300 | 400 | 1.138115 / 1.071941 | 0.247432 / 0.180065 | Arrival / safety refusal |
| [North offset, negative](https://github.com/frank8763/phase-/releases/tag/phase-v2845-offset-north-arrival-segments-segments-20261206) | 3,800 | 160 | 0.691191 / 0.685771 | 0.305151 / 0.221693 | Arrival / safety refusal |
| [North staggered, positive](https://github.com/frank8763/phase-/releases/tag/phase-v2841-staggered-refusal-segments-segments-20261206) | 3,290 | 5 | 0.269369 / 0.269369 | 0.243744 / 0.242913 | Safety refusal / safety refusal |
| [North staggered, negative](https://github.com/frank8763/phase-/releases/tag/phase-v2843-staggered-negative-segments-segments-20261206) | 3,160 | 160 | 0.317008 / 0.317008 | 0.245382 / 0.217662 | Arrival / arrival |

In the two phases with different strict arrival outcomes, the matched admission difference is localized to the braking segment of the recorded request. On the staggered north layout, both phases also had a matched braking admission difference, while the two variants shared the same final outcome within each phase. These cases separate the observed admission effect from whole-task completion. The full and axis-only variants recorded 114 and 116 proposal calls across the twelve phases. The full variant recorded more calls in three phases, fewer in two and the same number in seven. [Matched reconstruction](MATCHED_BRAKING_ATTRIBUTION_20261207.md) · [Realized calls](DYNAMIC_PROPOSAL_WORKLOAD_20261207.md)

### 5.4 Four-method static development comparison

On the staggered north static layout, the four methods received the same measured reset, first noisy lidar, geometry, route and 1,600-step maximum commitment. All four completed a 2,200-step brake and passed the independent audits. Their 32,560 native steps replayed exactly. The minimum measured clearance across the four runs was 0.271711 m and the audit recorded zero bad contacts.

| Method | Outcome | Motion steps | Stopped distance (m) | Heading error (rad) |
|---|---|---:|---:|---:|
| RP-CCR | Strict stopped arrival | 8,560 | 0.393303 | 0.137870 |
| RPP | Bounded nonarrival | 7,360 | 0.167610 | 0.322032 |
| DWA | Bounded nonarrival | 1,600 | 7.023082 | 0.031558 |
| MPPI | Safety refusal | 6,240 | 6.536102 | 0.123432 |

RPP stopped within the position component of the goal and exceeded the heading limit. Its saved-root diagnostic evaluated twelve registered arcs, four reverse arcs passed predictive admission and zero arcs reached the predicted strict pose goal. It adds no vehicle trials. [Static ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2814-staggered-static-four-methods-summary-20261206) · [Saved-root certificate screen](https://github.com/frank8763/phase-/releases/tag/phase-v2834-staggered-terminal-readback-screen-readout-20261206)

## 6. Discussion

The six-layout study shows an observed strict stopped-arrival difference under shared braking and evaluation rules. At the common 2,100-step cap full RP-CCR arrived five times, compared with three for its forecast ablation and three for RPP. The four matched contrasts locate which segment of the candidate explains a change in admission on those histories. The two extra arrivals show how this local effect accompanies a different measured outcome in some phases. The staggered pair shows that a changed admission can also preserve the same final outcome.

The results depend on registered route and map inputs, actor motion assumptions and the declared adaptations. Some adapted policies stop at the common forward command gate. A comparison of those systems includes their route, proposal and adaptation choices. Calls per phase quantify logged requests. They leave online latency and realized per-call work open. The measured samples share geometry within phase pairs and provide development comparisons at a fixed set of layouts. Transfer to the registered holdout distribution remains untested.

The motion and braking certificates rely on simulated state, actuator dynamics, sensing and declared obstacle behavior. Coverage on saved traces and physical-step replay support the recorded cases. Hardware operation and continuous-time safety remain open.

## 7. Conclusion

The tested RP-CCR system achieved audited strict stopped arrivals on registered Ackermann recovery tasks with a retained brake and measured-state replanning. Its six-layout development comparison recorded five strict stopped arrivals in twelve phases, including two phases where the full variant arrived and the axis-only variant safely refused. Across four matched requests, periodic history raised the braking clearance sufficiently to change admission under the original threshold. These observations support a localized mechanism and observed task differences within the declared simulation protocols.

## Data and implementation availability

The full evidence manuscript and phase ledgers preserve the protocol versions, audit lineage and original outcome counts. The reproduction package rebuilds the 60-slot table from six independent Release archives with Python's standard library and verifies their indexes and member hashes. It was tested in a clean directory. A complete simulation restore on an independent host still needs the pinned runtime and original controller dependencies. [Full evidence manuscript](MANUSCRIPT.md) · [Matched braking evidence archive](https://github.com/frank8763/phase-/releases/tag/phase-v2848-matched-braking-manuscript-20261207) · [Six-layout reproduction package](https://github.com/frank8763/phase-/releases/tag/phase-v2838-dynamic-table-reproduction-20261207)

The V2852 registration preserves the planned layout assignments and statistical rules. The V2856 archive preserves the analysis code, the readout of the unexecuted ledger and the checks on synthetic test cases. [V2852 registration archive](https://github.com/frank8763/phase-/releases/tag/phase-v2852-confirmation-redesign-20261207) · [V2856 analysis archive](https://github.com/frank8763/phase-/releases/tag/phase-v2856-confirmation-analysis-dry-run-20261208)

## References

1. Fox, D., Burgard, W., Thrun, S. The Dynamic Window Approach to Collision Avoidance. IEEE Robotics & Automation Magazine 4(1), 23–33, 1997. https://doi.org/10.1109/100.580977
2. Rösmann, C., Hoffmann, F., Bertram, T. Integrated online trajectory planning and optimization in distinctive topologies. Robotics and Autonomous Systems 88, 142–153, 2017. https://doi.org/10.1016/j.robot.2016.11.007
3. Macenski, S., Singh, S., Martín, F., Ginés, J. Regulated Pure Pursuit for Robot Path Tracking. Autonomous Robots 47, 685–694, 2023. https://doi.org/10.1007/s10514-023-10097-6
4. Williams, G., Drews, P., Goldfain, B., Rehg, J. M., Theodorou, E. A. Information-Theoretic Model Predictive Control: Theory and Applications to Autonomous Driving. IEEE Transactions on Robotics 34(6), 1603–1622, 2018. https://doi.org/10.1109/TRO.2018.2865891
5. Honda, K., et al. Stein Variational Guided Model Predictive Path Integral Control: Proposal and Experiments with Fast Maneuvering Vehicles. ICRA, 7020–7026, 2024. https://doi.org/10.1109/ICRA57147.2024.10611021
6. Rastgar, F., et al. PRIEST: Projection Guided Sampling-Based Optimization for Autonomous Navigation. IEEE Robotics and Automation Letters 9(3), 2630–2637, 2024. https://doi.org/10.1109/LRA.2024.3357311
7. Wabersich, K. P., Zeilinger, M. N. A predictive safety filter for learning-based control of constrained nonlinear dynamical systems. Automatica 129, 109597, 2021. https://doi.org/10.1016/j.automatica.2021.109597
8. Wabersich, K. P., Zeilinger, M. N. Predictive Control Barrier Functions: Enhanced Safety Mechanisms for Learning-Based Control. IEEE Transactions on Automatic Control 68(5), 2638–2651, 2023. https://doi.org/10.1109/TAC.2022.3175628
