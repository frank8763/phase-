# RP-CCR: execution-consistent recovery under partial observation

**Current draft pointer,28November2026:** [full manuscript and current claim boundaries](working_20261126/MANUSCRIPT.md). Its72closed common slots and20closed mechanism assignments supersede the dated progress counts below. The remainder of this file is historical drafting material, including its older abstract; it must not be used as the current results summary.

Current evidence update (23 November 2026): [current Methods/Results and claim boundaries](RESULTS_SCOPE_20261123.md). Historical whole-task comparisons remain separate from current author-baseline adaptations and the locked new-phase mechanism study. A genuine first TEB HCP query returned no selected optimized trajectory; it is not a whole-task comparison. The phase02 mechanism pair is closed without arrival in either variant, and the locked phase03 pair is closed with full-audit and pre-numerical admission gaps under the unchanged frozen source. This dated update takes precedence over older current-status descriptions below.

Historical status note (18 November 2026): see [the current roadmap](ROADMAP_20261118.md) and [current claim/evidence map](CLAIM_EVIDENCE_20261118.json). V1281 exposed fixed24 and three repeats passed; final comparative, held-out, real-time and hardware claims remain pending. The dated development narrative below is retained as historical draft material, not a statement of the current run.

Working manuscript, 9 November 2026. Internal research draft, **not submission ready**. RP-CCR retains the project's existing meaning; no new English acronym expansion is asserted. Planned components below are distinguished from implemented historical versions. Quantitative superiority, final-model dynamic acceptance and real-robot performance remain unestablished.

## Abstract — current working version, evaluation incomplete

Safely executing a local motion prefix does not establish recoverability to a task goal. We study RP-CCR for an Ackermann vehicle under partial observation and actuation effects, combining recovery-source selection, feedback execution, retained stopping evidence and replanning from the actual handoff state. The evaluation separates historical whole-task comparisons, declared author-baseline adaptations and a locked twenty-assignment experiment that changes actor phase within known courses. Earlier exposed fixed24 development and three repeats passed the original simulation contract. Eight new-phase assignments have now closed: two passed the complete goal/stop and independent numerical/physical audit gates, while six retained functional or technical non-successes. In the second phase, the complete method and the onward ablation produced identical39320-step actual trajectories; both passed own replay and independent prefix safety audit, but measured-handoff onward planning was refused. This phase therefore provides no observed completion gain from the pre-execution onward check. A genuine original TEB HCP query also returned no selected optimized trajectory under its declared Phase adaptation. In phase04, both variants completed with identical47320-step actual trajectories and complete audits passed; no onward-precheck arrival benefit was observed there either. These finite outcomes identify current method and adaptation boundaries. The present evidence does not establish current comparative superiority, unseen-map generalization, hard real-time operation or hardware performance; the remaining registered evaluation is incomplete.

## 1. Introduction

A safe finite motion and sustained task completion are different requirements. A mobile robot may safely execute a certified braking or retreat sequence yet end in a configuration from which no tested continuation satisfies its uncertainty-dependent constraints. Partial observation makes this distinction particularly relevant: stopping the robot does not stop a moving obstacle, and an uncertainty set can expand while the robot is waiting.

The research question is whether coupling recovery-corridor selection, progress and executable control handoffs reduces these deadlocks within a practical computation budget. Our scope is an Ackermann platform with limited-range measurements and explicitly declared obstacle-motion bounds. The proposed contribution must be evaluated against mature planning and control, rather than against an intentionally weak nominal tracker. We therefore use Nav2 as infrastructure and retain RP-CCR as the method under investigation.

The intended contributions are: (i) an execution-consistent formulation relating finite obstacle bounds to full-body motion and actuator constraints; (ii) a recovery-selection mechanism that explicitly examines finite continuation rather than only the ability to stop; and (iii) deadline-aware commitment and evaluation of retained and replacement controls. These are research targets, not completed claims. Integrating an existing navigation framework, repairing simulation geometry and implementing generic predictive filtering are not counted as algorithmic novelty.

## 2. Related work and differentiation

Navigation2 provides behavior-tree orchestration and a modular ROS2 navigation system, with real-world operation reported by Macenski et al. [1]. MPPI/IT-MPC provides a mature sampling-based optimization approach, including autonomous-driving experiments [2]. PRIEST combines sampling with feasibility-directed projection [3]; a vehicle-compatible implementation is required before using it as a measured baseline here. Predictive safety filtering already separates nominal control proposals from model-based constraint enforcement [4]. Consequently, merely adding a backup or uncertainty-aware check to a nominal controller is insufficient to establish our novelty.

The unresolved differentiation is the particular coupling of finite recovery progress, changing causal information and time-consistent executable handoffs. A full-text novelty review and experiments are still needed. Sources [1–4] establish relatedness and boundaries; their performance or guarantees are not transferred to our implementation.

## 3. Problem and assumptions

Let x contain robot pose, velocity and relevant actuator states, and let u be the actual actuator command. The plant evolves under a declared model class with input-amplitude and input-rate limits. The occupied robot region F(x) includes every collision-enabled body component, including wheels and the parked manipulator; a point or circular base approximation is insufficient for final safety evaluation.

At time t, causal measurements produce a set C_t of possible obstacle **centres** for an obstacle with declared radius r. Static occupied geometry is S. A speed bound v_o expands C_t to C_t ⊕ B(v_o τ). This centre-set convention avoids counting the obstacle radius twice. Measurement error, robot-state uncertainty, execution delay and model error must be included explicitly. Ideal simulator odometry is an evaluation assumption, not a real-robot localization result.

The current development course uses one small actor with a public 0.08 m/s Euclidean speed bound, 3 m sensing and a fixed dropout model. This does not imply coverage of a broader per-axis motion class, arbitrary occlusion, multiple actors or arbitrary maps. The pre-detection reactive contract is weaker than a guarantee against every possible unseen actor. An independent probability of dropout does not supply a deterministic maximum blind interval.

## 4. Finite-time geometric condition — conditional draft

For a candidate control sequence U, let R_U(τ) be a tube enclosing the robot's occupied set at physical time t+τ, including execution error and any delay before the new command can take effect. Let

D_t(τ) = C_t ⊕ B(v_o τ + r).

If C_t contains the true obstacle centre at t, the stated obstacle-motion bound holds, and R_U encloses the actual robot for every τ ∈ [0,H], then the conditions

    dist(R_U(τ), S) ≥ d_min,
    dist(R_U(τ), D_t(τ)) ≥ d_min,  for every τ ∈ [0,H]

are sufficient for that finite interval's separation. The argument follows set inclusion: actual occupied sets are subsets of the sets in the tested distances. This simple conditional observation is not itself a novel theorem. Current sampled native evaluations require an independently justified between-sample bound before they can be claimed as a continuous-time proof. An empirical error quantile cannot be silently substituted for a deterministic tube bound.

The interval begins at the current physical time, not at the completion of a solver. If a command may remain queued or retained for δ seconds, R_U must include those δ seconds and the obstacle set must advance over the same absolute time. Checking a trajectory as though it began immediately after an asynchronous solver finishes is insufficient.

The present system does not establish an invariant terminal set. A finite braking suffix therefore does not prove recursive feasibility or eventual arrival. These stronger claims are excluded unless separately justified.

## 5. RP-CCR mechanism — design to validate

The system maintains a reference corridor, a retained executable control sequence, its absolute validity interval, and causal information provenance. New candidates pair a reference with a legal control prefix and finite recovery continuation. A candidate is evaluated for full-body separation, executable actuator limits, progress and the feasibility of a predefined finite continuation. Lack of a tested continuation means lack of a witness within the specified candidate set, not proof that no physical solution exists.

The replacement is transactional: the active reference, executable command sequence and certificate interval change together after successful revalidation against the latest state and timestamp. A late, stale or rejected proposal leaves the retained sequence intact. At expiry, the system reports the finite contract's limitation; it cannot assert that emergency braking is indefinitely safe against a moving obstacle.

The research hypothesis is that preparing such replacements before the active sequence's usable margin collapses reduces safe deadlocks. An ablation must isolate the continuation check and trigger from changes to the nominal controller, actuator model, sensing and compute budget. Previous finite-tail variants have failed; the new integration cannot inherit a success claim from their components.

## 6. Implementation and runtime evaluation

Nav2 supplies the ordinary planner/controller/behavior infrastructure. As of 9 November 2026, the current development integration uses Smac Hybrid and a Regulated Pure Pursuit variant that projects the nominal Twist into the native Ackermann curvature limit before the original collision check. Earlier MPPI integration attempts remain failed engineering trials; they are not a qualified performance comparison. Native physics and low-level actuation advance continuously at 100 Hz; a 20 Hz navigation target is evaluated by measured timestamps, not assumed from configuration. Proposed GPU acceleration is optional and must have its model error and resource budget reported.

The latest development supervisor uses causal obstacle support bounds to trigger a finite retreat toward a previously observed robot pose. V897 required the temporary point goal and failed near its endpoint despite physically regaining finite stopping separation. V900 proposes a terminal region based on actual retreat progress and current causal separation, followed by actual braking and renewed observation before returning to the original goal. This change is under development, not a validated novel contribution or a replacement for a robust tracking-error bound. V901 then exposes a second mismatch: the historical route admitted during selection is replaced by a longer planner-generated route that fails finite-time admission. V903 tests retaining the actual reverse history as the recovery reference and revalidating that same reference at each fresh request. The unchanged final task tolerance and physical safety criteria are evaluated separately from temporary recovery completion. V905 and V907 expose a persistent cycle: actual retreat completion is followed by nominal paths toward the same blocked region. The global endpoint and the stationary holding predicate are not jointly selected;35 saved tracked path endpoints violate the contemporaneous six-second holding predicate. This retrospective mismatch is not a proof that every future continuation is infeasible. V908 prepares atomic observation snapshots and a common terminal gate; it does not yet provide an executable progress controller. The Nav2 implementation does not inherit the old RP-CCR 328-step certificate merely by sharing the method name.

Record sensing age, solver start/end, verification time, candidate age at commitment, actual actuator application and deadline violations. Separate online computation from offline replay, evidence compression and audit. A fair comparison gives all methods the same robot model, control authority, physical task, observation mechanism and hardware budget. Common offline physical evaluation does not require imposing our internal safety optimizer on every baseline.

## 7. Current evidence and planned evaluation

| Evidence | Status | Permitted interpretation |
|---|---|---|
| V657 historical static benchmark | 23/24 within its frozen finite benchmark | Historical version; one failure remains; not final-model dynamic evidence |
| V827 historical three-route development | Two new mains plus reused NS reference, three complete repeats | Development/repeat evidence; no new independent confirmation denominator |
| V828 dynamic confirmation | 8 attempted, 6 complete chains, 2 failures, 16 unexecuted | Failed/incomplete original campaign; no full-24 success rate |
| V855 later dynamic development | One failed WE main; 1.40 m remaining | Preserves finite feasibility/compute failure; not a completed dynamic method |
| V856 genuine Nav2 software interface | 6 m analytic task in 40.23 s; max lateral 0.0587 m | Interface/kinematic test only |
| V856 native actuator qualification | 0.20 m/s command, mean 0.0961 m/s; internal contacts | Failed native controller/model qualification; no Nav2 scene navigation |
| V857 assembly-filter model query | Physical arrays preserved; exact two-pair contact change; external collision fixtures retained | Zero-integration model-query qualification only |
| V857 original-model replay | One exact state step; serialization comparison error stopped batch | No corrected-model motion, causal speed improvement or full replay established |
| V857 one operational serialization continuation | Full original 1100-step state/contact replay exact; corrected-model actuator contract rejected before motion | Original failure preserved; corrected-model dynamics still untested |
| V858 corrected-model fixed controller | 0.20 m/s command, mean0.1861 m/s; corrected self contacts0 and own control replay error0 | Finite model/controller qualification, not navigation success |
| V858 Nav2 static WE | 4174 native steps, 4.855 m remaining; local control failure | Failed field development; safety/replay evidence retained |
| V859 inner yaw-feedback removal | Fixed-response yaw RMSE worsened0.0740 to0.0993 rad/s | Candidate rejected; not a route navigation trial |
| V860 MPPI prediction-speed initialization | Lifecycle bringup stopped before navigation commands | Candidate control effect not evaluated in that failed entry |
| V861 native fixed16 s body-command curve | Maximum position error0.0939 m, RMS0.0697 m, minclearance0.2850 m;1600 executed+1600 own replay | Short actuator-level curve only; no Nav2 path following or dynamic acceptance |
| V862 ready-before-physics MPPI integration | 180 s navigation timeout; 5.773 m remaining; safety and own replay passed | Failed single static development route |
| V863 official RPP, same static WE | 45.69 s native motion/braking; 0.241 m goal error; minimum clearance0.272 m;4569 executed+4569 own replay, error0 | One static development success; no route repeat, dynamic or held-out confirmation |
| V864 same RPP static NS regression | 38.45 s native motion/braking; RPP collision rejection, 2.281 m remaining;3845 executed+3845 own replay, error0 | Failed route; four remaining regression runs unexecuted; dynamic gate not reached |
| V884/V885 feasible-RPP static regression | Three fixed routes and three full repeats passed;54043 executed+54043 own replay;minimum clearance0.211161 m | Final-model finite static development, three tasks with repeats; no held-out dynamic claim |
| V894 causal-map dynamic WE | After detection and replanning, stationary waiting ended at clearance0.149958659 m, below0.15 m | Failed safety gate; stopping is not indefinitely safe against a moving actor |
| V898 forward/brake/reverse/brake platform qualification | 1200 executed+1200 own replay, error0 | Straight-line finite response only; not a reverse-turn tracking bound |
| V897 finite refuge dynamic WE | 11086 executed+11086 own replay, error0;minimum clearance0.269001 m;25-second temporary-goal timeout | Failed arrival;23 admitted refuge routes do not establish executable recovery completion;five remaining navigations unexecuted |
| V900 terminal-region preparation and first entry | 41 zero-model checks;3 actual t0 checks;first navigation stopped on stale ARM-ack scan,203 executed+203 own replay | Operational failure preserved;terminal-region behavior not reached in this attempt |
| V901 one ARM-ack continuation | 11666 executed+11666 own replay;minimum0.269073 m;19 Smac exit paths rejected;original goal2.793869 m away | Failed recovery: admitted historical route and returned planner route differ;all five remaining navigations unexecuted |
| V903 retained actual recovery reference | 18201 executed+18201 own replay;180s timeout,4.163225m remaining;zero refuge events | Failed before the changed recovery branch;global route repeatedly unavailable |
| V904 real Nav2 saved-failure diagnostics | Three fixed failed poses: isolated current-hard map/search alternatives failed;static oracle and verified soft-global reference produced paths | Zero-vehicle retrospective diagnosis;no held-out or navigation success claim |
| V905 reference/execution separation | 8146 executed+8146 own replay;one recorded retreat/brake/resume,second recovery has no admitted history;2.674348m remaining | Failed function and failed handling of rejected-selection audit;not confirmation |
| V907 retained recovery corridor memory | 12080 executed+12080 own replay,minimum0.269150m;three recorded recovery cycles,2.634226m remaining;one10ms pose/scan provenance mismatch | Failed progress and full causal event audit;physical/control replay checks do not override it |
| V908 common-contract preparation | Seven actual-tracker/concurrency checks and four terminal-gate checks;35/35 saved tracked path endpoints conflict with current hold predicate;three aligned hard-map Smac queries still fail | Zero vehicle work;not ready for integrated navigation or confirmation |
| Final-model algorithm comparison and held-out confirmation | Pending | No superiority estimate |
| Real robot | Pending | No sim-to-real or deployment claim |

The planned comparisons include genuine Nav2 MPPI, a second qualified Ackermann-compatible controller and RP-CCR on the same infrastructure. Mechanism ablations isolate finite continuation, early recovery triggering and optional learning proposals. Confirmation uses a previously unused locked task set, with development, error calibration, complete repeats and held-out outcomes counted separately.

Primary outcomes are strict arrival, physical contacts/penetration, minimum clearance, deadlocks, completion time, travelled distance and deadline violations. Failure timeouts remain part of the denominator. Reporting only completion times among successes would hide failed trials; paired rescue/harm and censored outcomes must be explicit. Trial count is an experimental design choice, not a journal-specified acceptance rule.

## 8. Vehicle model validity and limits

The present simplified vehicle model places front wheel collision cylinders within the chassis collision box. Front-wheel steering introduces an intermediate body, so parent–child contact filtering differs from the rear-wheel hierarchy. V856 saved states show sustained front-wheel/chassis contacts. V857 was stopped by interface errors before corrected-model motion. V858 subsequently retained compiler-owned name metadata and excluded only the two declared mechanical assembly body pairs while preserving the actual physical parameter arrays and external collision geometry. Under the same body commands and unchanged Adapter, the mean forward speed improved from0.0961 to0.1861 m/s, with corrected self contacts0 and exact own-control replay. V861 later qualified one short body-command curve. V863 subsequently reaches the goal on one static field route using official Regulated Pure Pursuit with unchanged physical gates. These finite engineering tests do not establish general route tracking or real-robot geometry validity.

A contact-filter correction is an engineering intervention, not evidence of algorithmic improvement. Real-robot geometry, wheel/ground parameters, actuator response and localization must still be checked. Any later comparison must use the same final model for every method; old outcomes cannot be combined with a changed model as homogeneous trials.

## 9. Discussion and conclusion — pending results

The current evidence supports studying finite safe recovery and sustained progress as separate questions, and it demonstrates the need to validate the vehicle model before interpreting controller failures. It does not establish that the proposed RP-CCR integration outperforms a mature navigation baseline. A defensible RAS submission requires final-model dynamic results, controlled ablations, equal-budget comparison, measured runtime behavior and application validation. The manuscript should be revised around the mechanism that survives those tests, even if that requires dropping an intended claim.

## References

[1] S. Macenski, F. Martín, R. White, J. G. Clavero. The Marathon 2: A Navigation System. IROS 2020. https://arxiv.org/abs/2003.00368

[2] G. Williams, P. Drews, B. Goldfain, J. M. Rehg, E. A. Theodorou. Information Theoretic Model Predictive Control: Theory and Applications to Autonomous Driving. https://arxiv.org/abs/1707.02342

[3] F. Rastgar, H. Masnavi, B. Sharma, A. Aabloo, J. Swevers, A. K. Singh. PRIEST: Projection Guided Sampling-Based Optimization For Autonomous Navigation. https://arxiv.org/abs/2309.08235

[4] K. P. Wabersich, M. N. Zeilinger. A predictive safety filter for learning-based control of constrained nonlinear dynamical systems. https://arxiv.org/abs/1812.05506

[5] MuJoCo 3.9.0. Collision filtering and MJCF contact exclusion reference. https://mujoco.readthedocs.io/en/3.9.0/computation/index.html#selection
