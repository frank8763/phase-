# RP-CCR: Measured-State Recovery for Ackermann Navigation under Partial Observation

**Internal draft, updated 7 December 2026.** The locked common comparison in `runs/v2130_common_results_readout/RESULT.json` records 72 closed and 48 unexecuted assignments among 120 registered slots. Later development comparisons and reference tests appear separately in Sections 6.8–6.18. Authors, affiliations and acknowledgements remain to be supplied.

## Abstract

RP-CCR integrates recovery proposals, predictive execution checks, certified stopping trajectories and replanning from measured handoff states for Ackermann navigation under partial observation. In a locked simulation comparison, RP-CCR completed 7 of 12 tasks, safely refused 2 and was technically censored in 3. Five evaluated baseline adaptations had zero audited arrivals under their registered interfaces. In a separate development comparison on six layouts with two actor phases each, strict stopped arrivals were 5/12 for full RP-CCR, 3/12 for its axis-only forecast ablation, 3/12 for RPP and 0/12 each for DWA and MPPI. Full RP-CCR alone arrived in two of the twelve forecast ablation pairs, with equal arrival status in the other ten. Matched-state checks identify changes in motion admission when periodic history tightens the moving actor's predicted region. The observed differences apply to the registered simulations and controller adaptations. Ranking on unseen layouts and online real-time performance remain open.

**Keywords:** Ackermann navigation; partial observation; recovery planning; predictive safety; reproducible evaluation.

## 1. Introduction

Navigation through constrained environments requires a sequence of feasible decisions. A vehicle may execute a collision-free prefix and stop safely, yet remain unable to find a continuation to its goal. This distinction matters when steering dynamics, limited observations and a moving obstacle change the conditions under which a proposed recovery can be executed. A continuation planned from a predicted endpoint also requires revalidation when the vehicle reaches a measured endpoint with updated observations.

Our research question is whether recovery proposals, checks of subsequent continuation, and replanning from the actual handoff state can improve task completion while retaining explicit execution constraints. RP-CCR implements these elements in a simulation pipeline with causal sensor inputs and a separate evidence evaluator. Proposed motions are not accepted solely because a geometric path exists. Their control requests, predicted physical response, stopping continuation and provenance are checked before execution. A subsequent segment is planned from measured state and control memory rather than an assumed exact arrival at the predicted endpoint.

We describe the recovery system and its assumptions, compare declared controller adaptations on locked common tasks and examine matched decisions within a separate six-layout dynamic development comparison. The paired comparisons locate a periodic-history effect at matched measured states and show how its effect on task completion varies by phase. A general safety theorem and ranking across unseen environments remain open.

## 2. Related work and comparison scope

The dynamic window approach selects dynamically admissible local motion commands [1]. Timed elastic band methods optimize trajectories and can explore distinct topologies [2]. Regulated pure pursuit is a path-tracking controller [3], whereas information-theoretic MPPI and SVG-MPPI optimize distributions over control sequences [4,5]. PRIEST combines sampling with projection-based optimization [6]. These methods differ in their required inputs, motion representations and role in a navigation stack. A path follower supplied with a shared path is not, by itself, a complete competing recovery planner.

Predictive safety filters already distinguish a nominal control proposal from the decision to apply or modify it [7]. Predictive control barrier functions introduce a recovery mechanism through an auxiliary soft-constrained predictive problem and terminal conditions [8]. We evaluate how the periodic-history intersection changes admission of the same recovery proposal and full brake at a measured state. The paired evidence establishes local admission effects and arrival differences in two registered phase pairs. The net task-level contribution across environments remains unresolved.

Our measured baseline identities include engineering adaptations. We report them as such. Published performance numbers and theoretical guarantees are not transferred to these implementations. PSF and PCBF must also be evaluated with an explicitly fixed nominal controller, system model, uncertainty description and terminal conditions; they cannot be treated as ready-made independent navigation policies.

## 3. Problem formulation and assumptions

Let the vehicle state be \(x_k\), its retained control memory be \(m_k\), and a requested motion command be \(u_k\). The simulator, actuator mapping and controller state determine the subsequent physical state. Online decisions use the public static map, current vehicle information and the registered causal range-observation interface. Actor truth is reserved for sensor simulation and offline evaluation. Actual observations need not be identical across methods after their trajectories diverge, even when sensor seeds and observation rules agree.

The dynamic tasks use a known map, three courses, a single moving actor and a declared motion class. New phase values change actor timing within those courses. They are not independent unseen maps. Accurate simulation state and the declared observation model are assumptions; hardware localization and sensing performance have not been established.

The current original execution contract includes tracking checks of 0.04 m position, 0.035 rad heading and 0.015 steering, an actual clearance floor of 0.15 m, the original conservative prediction reserves, a complete 2,200-native-step stopping continuation, and a 200-step error-stop closure where applicable. Full state, control and mocap replay is evaluated against the original \(10^{-8}\) tolerance, together with contact, self-contact and causal-source checks. These conditions are not interchangeable with thresholds from other historical study versions.

Task completion requires the registered goal condition, its stopping requirements, complete evidence and the applicable independent checks. A safe prefix, small final goal distance, successful process exit or completed archive is not a whole-task arrival.

## 4. Recovery and execution procedure

RP-CCR maintains a current route or recovery proposal, a measured state and controller memory, a causal obstacle estimate, and retained execution evidence. Depending on the registered course and branch, the system considers direct continuation, a refuge followed by onward continuation, or a current-state fallback proposal. Known-course reference proposals are declared prior information; they are not evidence of a universal route generator.

The conceptual procedure is:

1. Form the current state and causal observation record, preserving its native timestamp and provenance.
2. Construct or retrieve an allowed reference proposal. Any control and response evidence required for the current plant is regenerated from the applicable measured state; historical controls or certificates are not attached to a new plant.
3. Evaluate command admissibility, predicted response and the complete retained stopping continuation under the original contract.
4. For the registered onward-check branch, test a finite continuation before admitting the initial recovery prefix. This precheck is a finite search witness, not a guarantee that later planning will succeed.
5. Execute the admitted prefix with current feedback and checks. Preserve the canonical reason when no candidate satisfies the execution contract.
6. At handoff, obtain the actual state and current observation record. Replan or revalidate onward motion from that state. A predicted handoff is not substituted for the measured one.
7. At termination, retain actual state and control capture, perform the required replay and independent evaluation, and classify the outcome.

The temporal branch evaluates the registered waiting candidates only after the retained proposal sources have completely refused and the original time reserve permits entry. Its selection rule maximizes complete reserve slack, using shorter wait as a tie breaker. The `no_time` variant preserves candidate computation but removes nonzero waits from selection eligibility. The `no_onward` variant removes the pre-execution onward search and replaces composed-route feedback admission against the original goal with standalone-prefix feedback admission against the prefix endpoint. The actual task goal and measured-handoff replanning requirement remain unchanged. The latter is an intervention on continuation checking and its computation cost; shared prefix/composed acceptance sets are not established. Inactive, interrupted and unknown branches remain in the outcome record. Section7.1 specifies the contrast boundaries.

### 4.1 Conditional geometric interpretation

Let \(R_U(\tau)\) contain the actual vehicle footprint under a candidate command sequence, including the assumed execution error, and let \(O(\tau)\) contain the obstacle occupancy consistent with causal observations and the assumed motion bound. If both set containments hold throughout an interval and

\[
\operatorname{dist}(R_U(\tau),O(\tau))\geq d_{\min}
\quad\text{for every }\tau\text{ in that interval},
\]

then the actual sets satisfy that separation over the interval. This is an elementary conditional set-inclusion argument, not a novel theorem. The current discrete native-step audits do not independently prove the required continuous-time containments. Between-sample motion, model uncertainty, execution delay and the beginning of the validity interval require explicit treatment before making a continuous-time safety claim. Safe stopping also does not guarantee indefinite safety against an obstacle that continues to move.

## 5. Experimental design

### 5.1 Separate evidence cohorts

We keep the following cohorts distinct: earlier static acceptance; exposed dynamic fixed24 development and its repeats; the current twelve-task common comparison; and the twenty-assignment mechanism study. Repeats do not increase independent sample counts. Development tasks, earlier failed versions and new-phase observations are not pooled into a larger success rate.

The common registry contains ten methods and twelve locked tasks, giving 120 slots. Six methods have completed all twelve evaluations. The snapshot contains72 closed slots: seven audited whole arrivals,53 valid finite refusals and twelve technical/evidence censors. Four methods retain48 unexecuted slots. No task is active in this reporting snapshot. Unexecuted methods are reported as unexecuted, not as zero-success methods. Runtime archive completion is recorded separately from scientific closure.

### 5.2 Actual baseline identities

| Method | Evaluated implementation and disclosed interface | Relevant configuration or limitation |
|---|---|---|
| RP-CCR | Current original-contract recovery system | Course-dependent recovery proposals and finite source search; current-state revalidation |
| DWA | Pinned PythonRobotics reference with Phase Ackermann admissibility filtering | Forward configuration 0.08 m/s; public static information and causal current range points |
| TEB | Pinned original HCP core with vehicle geometry and upstream saturation mapping | Forward configuration 0.08 m/s; original raw curvature may violate the common execution domain |
| RPP | Pinned Nav2 core through the declared ExecutableRPP adaptation | Speed limited to ±0.1 m/s, near-zero deadband, yaw projection, 1.5 s projected-pair collision recheck; lookahead 0.6/0.3/0.9 m |
| MPPI | Pinned Nav2 core through coherent/deadband vehicle adaptation | 1,000 samples, 56 steps of 0.05 s, one iteration, speed ±0.1 m/s; persistent optimizer |
| SVG-MPPI | Declared persistent author-core vehicle interface | Registered 8,000 samples, 100 gradient iterations and 10 SVGD iterations; current route and stopping checks |

Common task fields do not imply identical controller speeds, identical priors, identical search budgets or equal total computational work. The current experiment measures these declared systems under their interfaces. It is not an unmodified-native comparison of the original papers. In particular, forcing a shared stopping or command constraint on a controller can determine its outcome before its native avoidance behavior is observed. This influence must be discussed rather than attributed automatically to the underlying algorithm.

The original common-input contract lacks channels required by full SCCR. A separate equal-camera/depth group has been authorized for all reference methods, with final tasks and versions still unregistered. Actual acquisition of24 rendered-depth features was validated through a disclosed camera binding. Later components acquired complete186-input observations and evaluated the frozen policies in their registered limited scopes; ongoing live acquisition for all methods and whole navigation remain unqualified. PRIEST's saved point-obstacle representation conflicts with its fixed initial state; this is an adapter applicability limitation, not a formal navigation failure. PSF and a declared PCBF variant passed short original-vehicle components; a longer PCBF component terminated on optimizer non-convergence. These components do not occupy the48 remaining formal slots or establish the original papers' theoretical assumptions.

### 5.3 Outcome definitions and statistical scope

We use three closed-outcome categories. An audited whole arrival satisfies the complete goal and evidence conditions. A valid finite functional refusal records a method refusal with complete applicable closure and independent prefix evidence. A technical/evidence failure records an execution, source, capture or audit deficiency that prevents interpretation as a clean algorithm outcome. A primary functional error can coexist with a technical censor; classification is not inferred from the first error string alone.

All registered tasks remain in the denominator. Technical failures are not deleted to improve a success rate. At this stage, results are descriptive for the fixed tasks. The three courses and repeated phase structure limit independence. We do not report a population superiority test or treat exact repeats as additional independent observations.

### 5.4 North dynamic paired protocol

The separate north comparison pairs controllers within each registered obstacle phase. Each arm reproduces 2,200 native steps from the archived stationary state, including full state, commands, actor pose, contacts and noisy range packets. The arms receive the same public route, geometry and sensor interface. The original source and per-phase tapes are pinned before execution. Actor truth enters scene construction and retrospective measurement checks. Online decisions use only the registered public geometry and causal observations.

The short-block wave offers commitment lengths of 800, 400, 160, 80 and 5 native steps at each of up to 24 decisions, with at most 19,200 new motion steps. Each accepted sequence carries a complete 2,200-step brake. The original prediction cutoff is 0.243534 m and the actual clearance floor is 0.15 m. The strict stopped goal requires position error at most 0.45 m, heading error at most 0.15 rad, terminal speed at most 0.03 m/s and the independent audits. Replay checks every recorded native state and control. The causal audit reconstructs the decision and verifies the realized reserve and actor coverage.

RP-CCR queried once per decision with a ceiling of 300,000 expansions and 60 seconds per native search. RPP and DWA queried once. MPPI could query up to twelve times and used the first eligible proposal. The axis-only intervention removes the periodic-history intersection from the admission envelope and shares the RP-CCR proposal code and budgets. Compute caps are held fixed within that ablation and the realized query and expansion counts are reported separately.

### 5.5 Six-layout development comparison at the 2,100-step commitment limit

The extension uses six separately registered layouts and two actor phases per layout. The four controller systems and the RP-CCR forecast ablation each receive both phases, for ten assignments per layout. Within a phase, every arm reproduces the same 2,200-step stationary history, including measured state, applied controls, actor pose, contacts and seeded lidar. The logged actor pose supports independent audit. Online forecasts use the registered public strip and causal observations from each arm, which can differ after motion diverges. All arms within a layout share its public map and signed forward route.

Each decision checks a standalone 2,200-step brake before evaluating motion. The common motion lengths are 2,100, 1,600, 800, 400, 160, 80 and 5 native steps. The protocol caps execution at 24 decisions and 24,000 new motion steps. A candidate must predict at least 0.005 m of goal progress and pass the original 0.24353421020226934 m clearance threshold with the complete braking tail. The execution audit checks the 0.15 m physical floor, contacts, full-state replay, causal lidar, actor coverage and reserve. Strict arrival uses the position, heading and rest gates in Section 5.4. An eligible initial stationary wait remains available under the frozen protocol.

The full and axis-only RP-CCR arms use the same proposer and work ceilings. The ablation removes the periodic-history intersection from the actor envelope. The baseline adapters retain their specified proposal schedules. The forward domain admits baseline responses with successful native status, finite commands and a forward speed and yaw rate within the shared limits. Rejected standalone brakes and failed prediction certificates for progress-bearing motion supply safety refusals. Responses yielding no eligible motion without a progress-bearing certificate failure supply bounded nonarrivals. Evidence or execution errors are technically censored. A registered arm that never starts remains unexecuted. The two phase observations in a layout share geometry and are reported together. [Phase assignments and source ledger provenance](DYNAMIC_METHOD_DISPOSITIONS_20261207.md)

## 6. Results

### 6.1 Common comparison snapshot

**Table1.** Updated fixed-course snapshot verified against72 canonical result SHA256 records. Every method retains twelve slots; unexecuted methods are not assigned zero-success performance. The obsolete64-task figure is removed from this draft while its historical artifact is preserved.

| Method | Closed / 12 | Audited whole arrival | Valid finite refusal | Technical/evidence failure |
|---|---:|---:|---:|---:|
| RP-CCR | 12 | 7 | 2 | 3 |
| DWA | 12 | 0 | 10 | 2 |
| TEB | 12 | 0 | 10 | 2 |
| RPP | 12 | 0 | 9 | 3 |
| MPPI | 12 | 0 | 11 | 1 |
| SVG-MPPI | 12 | 0 | 11 | 1 |
| SCCR, PRIEST, PSF, PCBF | 0 each | Not evaluated | Not evaluated | Not evaluated |

RP-CCR achieved seven qualified arrivals among its twelve tasks. The course breakdown was two WEST_EAST, three NORTH_SOUTH and two EAST_WEST arrivals. Saved successful WEST_EAST branches used refuge-onward recovery followed by direct continuation. NORTH_SOUTH successes used the declared current-state fallback. These observations identify successful execution branches but do not isolate their causal contribution.

RP-CCR's two clean functional refusals concerned failure of finite search to provide a current whole-goal source and a mismatch with the registered normal-driving discovery condition. Its three technical/evidence failures remain non-successes, including a near-goal task whose evidence byte allowance was exhausted. None of these outcomes proves global physical infeasibility.

The ten valid DWA refusals occurred at the current-cycle complete-stop check. RPP had nine valid refusals; ten records contain a gear-domain first error, but one also has a technical limitation and must not be counted as a clean refusal. TEB includes finite optimizer-query and raw-curvature refusal boundaries. MPPI had eleven valid complete-stop refusals and one technical failure. SVG-MPPI's eleven clean closed refusals were also complete-stop refusals. Consequently, a table of zero arrivals alone would omit the principal scientific information about where each evaluated system stopped.

For SVG common04, 4,055 normal steps and 200 error-stop steps yielded 4,255 actual and replay steps. Maximum replay state/control/mocap error was zero, independent prefix audit passed, minimum actual clearance was 0.2669666896 m, and no secondary error was recorded. Whole-task arrival remained false. This illustrates why prefix safety and task completion are separate endpoints.

### 6.2 Mechanism study

The separate locked study contains twenty assignments: WEST_EAST full/no-onward pairs, EAST_WEST full/no-time pairs and NORTH_SOUTH full-method tasks. All assignments closed, with eight whole arrivals and twelve non-successes. One assignment has unknown native-step counts, which remain unknown.

The phase02 full/no-onward trajectories were identical and both failed to find a measured-handoff continuation. The successful phase04 onward pair also had identical trajectories. The successful phase12 time pair showed identical trajectories and did not enter the temporal selection branch. The observed pairs therefore do not establish an arrival gain from onward prechecking or waiting selection. Inactive branches do not establish that those mechanisms are generally unnecessary. Other pairs with incomplete evidence cannot be promoted to clean causal comparisons.

**Table2.** Disposition of the eight locked pairs. Here1means an audited whole
completion and0means that this composite endpoint was not established. A0
retains both functional refusals and technical/evidence gaps; it does not impute
physical infeasibility or a clean navigation failure. NORTH_SOUTH has no
registered ablation and is excluded from this paired table.

| Phase | Ablation | Full qualified whole | Ablated qualified whole | Full branch entered | Saved selection evidence |
|---|---|---:|---:|---|---|
|01|no_onward|0|0|Yes|Admission differs; choice and benefit unresolved|
|02|no_onward|0|0|Yes|Same refuge; both noncomplete|
|03|no_onward|0|0|Unknown|Evidence incomplete|
|04|no_onward|1|1|Yes|Same refuge; both complete|
|09|no_time|0|0|Unknown|Evidence incomplete|
|10|no_time|0|0|No|Temporal selection bypassed; both noncomplete|
|11|no_time|0|0|Unknown|Evidence incomplete|
|12|no_time|1|1|No|Temporal selection bypassed; both complete|

Each arm therefore has2/8qualified whole completions, giving a descriptive
paired composite-endpoint difference of0/8. This is neither an equivalence
test nor an identified causal effect: evidence gaps, inactive branches and the
fixed exposed task population prevent those interpretations. The eight whole
assignments in the twenty-assignment total decompose into four unpaired
NORTH_SOUTH controls plus the four assignments in the two jointly successful
pairs. They are not eight independent examples of a positive mechanism effect.

Across the eight full arms, branch entry is recorded in three, bypassed in two,
and unknown in three. The onward subset has three entered and one unknown;
the temporal subset has two bypassed and two unknown, with no recorded temporal
entry. Unknown evidence is retained as unknown rather than recoded as an
inactive mechanism. Phase01 provides an admission-stage development lead: the
full method rejects the available onward proposals while the ablation admits
a prefix. Its incomplete evidence does not establish changed trajectory safety,
saved total work or a whole-task benefit. Future attribution must record the
intervention changing admission or selection and then its complete audited
consequence; branch entry or jointly successful endpoints alone are insufficient.

### 6.3 Earlier evidence, kept separate

Earlier static acceptance produced 23 strict arrivals in 24 tasks, with three same-version repeats and 27 physical audits. It was restricted to the registered known-map and initially unknown static-obstacle conditions. Dynamic fixed24 development subsequently completed all 24 exposed tasks and three exact repeats under its original contract. The development exposure prevents interpreting that 24/24 result as independent generalization.

Historical SCCR cohorts used different contracts. In G4C, SCCR completed 60/100 tasks and the old DWA-C3 adaptation completed 61/100. In Final300, SCCR completed 214/300 and the old Phase21-v11 system completed 165/300; collision and computation tradeoffs remained. Phase21-v11 is not relabelled as current RP-CCR, and these cohorts are not merged with the common comparison.

### 6.4 Efficiency evidence and missing measurements

The earlier64-task reporting snapshot contained saved machine elapsed time for62 tasks; two values were missing. This historical availability count is not extrapolated to the updated72-task snapshot. These values include closure work and differ in trajectory duration, termination stage and evidence reconstruction. They cannot rank online controller efficiency. Complete normal/static/native model work is not fully instrumented; reported q1159 counters cover a subset only.

The terminal SVG `query_wall_s` field stores the last query duration, as established by the saved worker source. It is not cumulative solve time and cannot yield P95. Online control latency quantiles, deadline misses and execution-delay effects remain unestablished. A future fixed-source timing study must distinguish sensing, estimation, proposal generation, certification, transfer, command application, recording, replay and offline audit.

### 6.5 Subsequent capability development, excluded from Table1

These exposed development components do not constitute independent confirmation. PSF executed250 fresh control queries,1250 normal native steps and the complete2200-step stop. Its endpoint displacement was0.9610509758m, while the original goal remained7.0389490476m away. It did not encounter the moving actor. All3450 actual/replay steps matched with zero state/control/mocap error and contact mismatch; the independent501-profile audit passed. This establishes sustained local execution, not whole-route arrival or avoidance competence.

The declared PCBF engineering variant retained strict optimizer status/residual and hard-body checks while using minimal-feasible slack initialization and permitting its intended soft prediction tightening. Its20-query component passed2300 actual/replay steps. The longer component's82nd auxiliary solve returned SLSQP status8 with success=false despite a small residual. Execution stopped after81 applied queries (405 normal steps), followed by200 error-stop steps. All605 actual/replay steps and the independent prefix audit matched. This numerical non-success is retained without retry or reinterpretation as convergence; it is not a collision or proof of global infeasibility.

SCCR's inherited66-dimensional core contains24 rendered-depth patch features, additional to50 appended camera/depth features. The original camera lookup was absent from the current model. A separately disclosed binding to the existing camera acquired three real64x64 frames at native0,5,10; these were not all-ones fallback data. Original24-feature extraction matched independent recomputation, rendering preserved the measured integration state, and2210 actual/replay steps with complete stopping and independent audit passed. This qualifies acquisition of those24 features, not the other inputs or the full learned policy. Factory-internal model, renderer and policy counts remain unknown. A later component assembled the complete observation on three saved measured-state fixtures and evaluated the two frozen107/186-input actors against SB3 deterministic references. Maximum action differences were5.96e-8 and4.17e-7 under the preregistered1e-6 threshold; neither comparison was byte exact. This used six direct forwards and two three-row reference batches, with no new physical steps or training. The saved fixtures belong to one exposed case. Subsequent V2170/V2176 components acquired complete measured186-input packets and evaluated the frozen actors in their limited registered scopes; V2171/V2173 separately checked risk and inner-controller arithmetic. Persistent live sensing/control for the proposed matched group and full SCCR navigation remain unqualified. The first pre-inference import-binding failure remains separately recorded; its one entry correction did not change the policies or tolerances.

PRIEST's saved original input placed all50 inflated obstacle constraints in conflict with the fixedt0 state. A predeclared four-disc vehicle enclosure passed512-heading enclosure checks but still left two initial conflicts. No new optimizer or vehicle navigation was launched from this incompatible representation. This is an input applicability limitation, not an executed formal failure.

These findings motivate independent capability positive controls and a new frozen equal-information comparison. They do not retrospectively repair old results or establish fair baseline treatment by themselves.

The subsequent exposed PSF long-route attempt completed 999 numerical queries and 4,995 normal native steps before a byte-grant refusal, followed by the prescribed 200-step error stop. Its 5,195 actual steps and exact own replay were captured; all 1,998 saved prediction profiles passed the first independent prefix audit. Endpoint displacement was 3.835m, while the original goal remained 4.473m away and no actor return had been detected. This is an auditable technical censor with a nontrivial curved driving prefix, not a whole arrival or a dynamic-avoidance result.

A separate PCBF development experiment applied fixed variable units to the same ideal nonlinear program. On four saved inputs and a synthetic open positive, both optimization stages converged with the original success and residual gates; a synthetic occupied negative remained inadmissible under the unchanged exact hard-geometry check. The known saved input that previously returned auxiliary status8 returned status0 after conditioning. The twelve new numerical returns passed a first arithmetic audit without another solve. This is exposed numerical-development evidence; physical validation of the conditioned implementation remains pending. The worker wrote all numerical evidence before a NumPy-boolean final-console serialization error; the outer pipeline remains recorded as failed.

A subsequent fixed-input interface check(V2184) executed exactly one query
with the newly declared signed-gear DWA integration and one with upstream raw
RPP ABI2. On the same exposed historical causal measurement and0.6m nominal
segment, they returned finite nonzero speeds of approximately0.01 and0.1m/s,
respectively, and passed the same strict command predicate without output
repair. No original plant, physical step, replay or formal task was executed.
This checks native integration, not tracking, conservative stopping, navigation
capability or fairness of the complete future comparison. It is excluded from
Table1.

The subsequent V2185 fixed-output stopping-prediction scope did not reach a
Predictor. A strict dependency guard refused a legacy file missing from its
frozen source inventory. All four planned prediction profiles remain
unexecuted; source/runtime evidence recovery closed without retrying the
controllers or changing the failure. This technical binding result is not a
DWA/RPP stopping refusal. Source-catalogue/report preparations V2188–V2189
also closed without numerical permission. Saved-data interface checks,
including equal186context and measured-route progress, remain software data
checks; they do not qualify live observation, cusp transitions or physical
execution. All are excluded from the common and mechanism denominators.

### 6.6 Locked-task outcome disposition

![Disposition of all 120 locked method–task slots](figures/common_120_disposition_20261127.png)

**Figure 1.** Every locked method–task slot in the 27 November snapshot. A denotes an audited whole arrival, R an auditable finite refusal, T a technical censor, and a dash an unexecuted slot. The twelve tasks are repeated phases/directions within the same known field, not independent maps. Development components, source-only failures and current unfinished runs are excluded. An R label establishes evidence closure for the recorded refusal; it does not by itself establish native-method applicability, interface fairness or statistical superiority.

### 6.7 Held-out static comparisons and measured dynamic mechanism tests

The two held-out static registries contain 16 method–layout assignments. On the two layouts where all four candidates ran, DWA reached one strict goal and safely refused one run. RP-CCR, RPP and MPPI each safely refused both runs. The other eight assignments remain unexecuted. The compared runs shared the compiled map, full starting state, initial noisy lidar, command cadence, application gate and complete braking tail. The observed DWA arrival is retained in the formal results. [Held-out static registry results](../../PHASE_COMBINED_HELDOUT_STATIC_20261206.md)

On the same reserved dynamic route in two measured actor phases, the longer certified commitment produced two strict arrivals, with terminal distances of 0.415595 m and 0.415367 m. The matched five-step arms safely refused, with terminal distances of 5.297803 m and 5.307179 m. Each pair used the same measured departure state, fixed requests, causal forecast and complete 2,200-step braking rule. The measured state, control, range and contact traces agreed through 13,000 steps in the east phase and 8,190 steps in the west phase. All four runs passed exact replay and physical and causal audits.

At those same departures, a saved-state intervention changed the causal actor envelope while holding the 3,400-step request, full brake and prediction gate fixed. Periodic history admitted both requests, with actor clearance bounds of 0.283006 m and 0.308339 m. The original axis-cell envelope refused both, at −0.516280 m and −0.500969 m, while admitting both standalone full brakes. The periodic-history certificates reproduced the live records exactly. All envelopes covered the measured actor at the checked times.

In the two physical axis-cell arms, the same first request was refused at the matched departure and the certified 2,200-step brake completed. The east and west arms ended 6.271156 m and 6.271322 m from the goal. Across 23,030 physical steps the traces replayed exactly, minimum measured clearance was 0.297666 m, and independent physical and causal audits passed with zero bad contacts and zero actor coverage gaps. The measured contrast attributes first-block admission to periodic history under the tested fixed requests. The dynamic contrasts concern one route, with phase-specific departure times selected using measured qualification windows. They add no assignments to the formal registries. [Paired trajectories, ablation table, and archived evidence](../../PHASE_VERTICAL_RESERVED_MATCHED_PHASES_20261206.md)

![Forecast admission and measured final distance at the same two departures](../../../runs/v2597_vertical_axis_envelope_paper_readout/drive/RESERVED_ROUTE_AXIS_ABLATION.svg)

**Figure 2.** The left panel reports the signed actor clearance lower bound for the first motion block and full brake, with the 0.243534 m prediction cutoff dashed. The right panel reports measured terminal distance, with the 0.45 m positional cutoff dashed. Strict arrival also requires the registered heading and terminal-speed criteria. The public strip was evaluated on saved states.

In a subsequent native-proposal comparison, RP-CCR and DWA completed a common 3,400-step commitment and complete brake in each phase. Goal distance decreased by 2.636 m in each RP-CCR arm and 0.310 m in each DWA arm. All four are bounded nonarrivals. The west RPP arm completed the physical record and exact replay, but the independent audit found a negative time-aligned clearance reserve of −0.197728 m. The arm remains a technical censor. The other three registered slots did not qualify for the physical wave under the shared eligibility rule. This comparison fixes the time allowed for the first commitment and preserves each method's speed and curvature output. [Native first-block outcomes](../../PHASE_VERTICAL_NATIVE_MATCHED_COMMITMENT_20261206.md)

A west-phase follow-up used the shared 2,600-step duration from the original screen and repeated the same native commands with the complete brake. RPP and DWA reduced goal distance by 2.342 m and 0.238 m, with minimum audited reserves of 0.053 m and 0.112 m. Both arms passed exact replay and the independent safety and causal audits. The earlier 3,400-step RPP result remains a technical censor. This follow-up isolates an effect of the braking switch on verified execution within one measured phase.

![West-phase goal distance at two matched commitment lengths](../../../runs/v2603_vertical_duration_paper_readout/drive/WEST_COMMITMENT_DURATION.svg)

**Figure 3.** For each method, both measured runs matched exactly through native step 9,515 in state, control, range and contact. The gray dotted line marks the shorter arm's brake switch. The red dotted line marks the first failure of the time-aligned reserve on the longer RPP trajectory.

A west-phase RPP re-entry comparison started both arms at the same measured post-retreat stop. The original and rebuilt routes used the same native controller configuration, measured input, 400-step duration and complete 2,200-step brake. Goal distance decreased by 0.179 m with the original route and 0.368 m with the rebuilt route. The route change also changed the native speed request from 0.05 to 0.10 m/s. Both runs ended at the fixed block boundary without reaching the goal and passed exact replay and independent physical and causal audits. In the saved-state screen the rebuilt route failed the static prediction gate at 800 steps and above. [RPP re-entry route pair and verified archive](../../PHASE_VERTICAL_NATIVE_MATCHED_COMMITMENT_20261206.md#rpp-re-entry-route-pair)

From the same archived post-retreat stop and public route, the original shared follower had a modeled static clearance lower bound of 0.207 m. The selected rear-axle tracker gave 0.252 m against the original 0.244 m prediction cutoff. The single measured tracker arm executed 4,215 forward steps and the complete 2,200-step brake. It ended 0.345 m from the goal, with a heading error of 0.045 rad, and was classified as strict arrival. The 25,330-step trace passed exact replay and independent physical and causal audits. This development arm uses a shared tracking proposal and adds zero formal assignments. [Shared tracker model comparison and measured recovery](../../PHASE_VERTICAL_NATIVE_MATCHED_COMMITMENT_20261206.md#qualified-shared-tracking-recovery)

The separate recovery wave produced 2 strict arrivals, 0 safety refusals, 0 bounded nonarrivals, 0 technical censors and 0 unexecuted arms. Every audited continuation uses an exact RP-CCR prefix followed by the common shared tracker and full brake. The conditional transfer uses one layout and adds zero formal assignments. [Two-phase shared tracker transfer](../../PHASE_VERTICAL_NATIVE_MATCHED_COMMITMENT_20261206.md#shared-tracker-transfer-after-two-rp-ccr-prefixes)

![Static forecast and measured terminal distance in two actor phases](../../../runs/v2629_vertical_tracker_transfer_paper/drive/SHARED_TRACKER_TRANSFER.svg)

**Figure 4.** The left panel compares the two static forecast lower bounds at each measured start. The right panel shows measured distances before and after the audited continuation. Strict arrival also uses the original heading and terminal speed criteria.

In a separate static development comparison on the staggered layout, all four conditional branches reproduced the same 3,410-step measured prefix and met the same stopped-to-forward certification rule after their reverse legs. RP-CCR reached the strict goal at 0.158 m and 0.088 rad using its route-priority proposal and the shared terminal correction. RPP and MPPI completed certified braking after later motion proposals failed the common predictor. DWA returned a reverse command during the forward segment and stopped without reaching the goal. All four episodes passed full replay and independent physical and causal audit with no bad contacts. The comparison describes the tested policies on one layout and adds zero formal assignments. [Measured paths and outcome ledger](../../PHASE_STAGGERED_EQUAL_SHIFT_20261206.md)

![Measured static paths and stopping distances](../../../runs/v2665_staggered_equal_shift_paper/drive/STAGGERED_CONDITIONAL_SHIFT.svg)

**Figure 5.** The left panel shows the shared prefix and subsequent measured trajectories. The right panel shows goal distances at each measured reverse stop and at the final full stop. The vertical line is the positional arrival limit. Actual arrival also requires the original heading and stopped-speed conditions.

We subsequently gave the four methods the same commitment opportunities in two actor phases of the same dynamic corridor. Within each phase, every audited arm reproduced the measured stopped prefix. At each decision, the common predictor evaluated a proposed forward segment up to 3,400 native steps followed by the complete 2,200-step brake. RP-CCR used route-guided profiles and an approximate proposal allocator. A separate exact predictor made the admission decision. RPP and DWA queried once at each decision, while MPPI could make up to twelve queries and take the first admitted reply. The eight slots yielded 2 strict arrivals, 5 safety refusals, 1 bounded nonarrivals, 0 technical censors and 0 unexecuted slots. The result is a conditional development comparison on one corridor. It adds zero formal assignments. [Complete endpoint table and archives](../../PHASE_VERTICAL_EQUAL_LONG_COMPARISON_20261206.md)

![Goal distance from the measured shared stops](../../../runs/v2676_vertical_equal_long_paper/drive/VERTICAL_EQUAL_LONG_COMPARISON.svg)

**Figure 6.** Measured goal distance in each actor phase. Solid traces show forward execution and dashed traces show complete braking. The dotted line marks the positional arrival limit. A circle marks a strict arrival.

On the prospectively registered north shifted-west opening, RP-CCR reached the strict stopped goal at 0.374 m. RPP, DWA and MPPI each completed the brake after failing to return further forward progress and remained outside the strict goal. The four arms shared the measured reset and first lidar packet, public route, motion durations and original safety gates. All four passed full-state replay and the independent physical and causal audits. The four validation slots are separate from the earlier formal denominator. The result supports a conditional static system comparison on this map. [Complete outcomes and method budgets](../../PHASE_PROSPECTIVE_STATIC_FOUR_METHODS_20261206.md)

![Measured static progress and stopped pose](../../../runs/v2680_prospective_static_paper/drive/PROSPECTIVE_STATIC_COMPARISON.svg)

**Figure 7.** Solid curves show forward motion and dashed curves show complete braking. Dotted lines mark the registered position and heading limits. Strict arrival also requires the original stopped-speed criterion.

On the prospectively registered east offset approach bar, the independently audited five-leg reference reached the goal at 0.298 m. In the separately registered matched comparison from reset, all four configured methods completed braking and ended as bounded nonarrivals. RP-CCR and MPPI executed portions of the initial reverse leg. RPP and DWA stopped in the first forward leg. All recorded steps passed exact replay and the independent safety and causal audits. The favorable north-map result is therefore limited to that map in these two validation comparisons. [Both endpoint tables and complete evidence](../../PHASE_TWO_PROSPECTIVE_STATIC_LAYOUTS_20261206.md)

A separate conditional continuation on the east signed route reproduced the four earlier stopped gear entries, then executed 7,600 forward native steps and a complete brake under the original supervisor. The final measured distance was 0.310 m and the continuation met the strict stopped goal. All recorded steps passed exact replay and independent physical and causal audits. The route-specific continuation used previously selected same-gear corrections and is outside the two-map four-method denominator. [Conditional endpoint evidence](../../PHASE_EAST_CONDITIONAL_COMPLETION_20261206.md)

![Conditional east route](../../../runs/v2704_east_signed_completion_readout/drive/EAST_CONDITIONAL_COMPLETION.svg)

**Figure 8.** Measured forward and reverse segments are colored by gear. Dashed tails are complete stops. The dotted line marks the positional arrival limit.

### 6.8 Independent north dynamic layout and first-action admission

The north shifted-west opening was tested with a horizontal obstacle at two registered starting phases. The long-block RP-CCR arm starting at the east-phase 2,200-step stationary state reached the strict stopped goal with 0.408 m position error and 0.137 rad heading error. Its 13,940 recorded steps replayed exactly, with zero bad contacts and both independent audits passed. The axis-only arm was technically censored by the execution-reserve audit. That long-block wave closed with one strict arrival, one technical censor and eight unexecuted slots. The audited arrival establishes feasibility for that condition. [Long-block evidence and outcome ledger](../../PHASE_NORTH_DYNAMIC_PAIRED_CLAIMS_20261206.md)

In the separately registered 800-step wave, the east-phase full and axis-only RP-CCR arms reproduced the same measured state, control, contact and lidar history through native step 4,600. They returned the same native proposal at that decision. With periodic history, the 80-step proposal followed by the complete 2,200-step brake had a 0.282141 m actor clearance lower bound and passed the 0.243534 m cutoff. With axis cells alone, the same proposal and brake gave 0.190635 m, so the supervisor selected a five-step block. The first actual control difference occurred at step 4,621. This matched decision isolates the effect of the periodic-history intersection on admission.

Both east-phase arms later refused further motion and completed their retained brake. The full arm advanced 2,540 steps and stopped 5.892 m from the goal. The axis-only arm advanced 2,420 steps and stopped 5.984 m from the goal. The arms used 17 and 8 native calls and 1,324 and 549 total search expansions under the same per-call and decision limits. The overall progress difference therefore includes the additional work allowed by the subsequent closed-loop decisions. Both traces passed exact replay and independent causal and physical audits. [Full RP-CCR archive](https://github.com/frank8763/phase-/releases/tag/phase-v2716-north-matched-shorter-commitment-east-rp-ccr-20261206) · [Axis-only archive](https://github.com/frank8763/phase-/releases/tag/phase-v2716-north-matched-shorter-commitment-east-rp-ccr-axis-20261206)

In the west phase, the two configurations each executed 2,420 steps of forward motion and the complete brake. Their 6,820-step state, control, lidar and contact records were identical. Both used eight native calls and ended in safety refusal at 5.984 m. The two phases show that the effect of the periodic-history intersection on committed motion depended on the observed history. [Full RP-CCR archive](https://github.com/frank8763/phase-/releases/tag/phase-v2716-north-matched-shorter-commitment-west-rp-ccr-20261206) · [Axis-only archive](https://github.com/frank8763/phase-/releases/tag/phase-v2716-north-matched-shorter-commitment-west-rp-ccr-axis-20261206)

The complete short-block wave contained eight safety refusals, two bounded nonarrivals and zero strict arrivals across ten slots. Every arm completed the full brake and passed exact replay and both independent audits over a combined 72,540 recorded native steps, including the repeated matched prefixes. RPP stopped 0.176 m closer than full RP-CCR in the east phase, while RP-CCR finished 0.011 m closer in the west phase. Both MPPI arms were bounded nonarrivals. These phase-specific outcomes delimit the local admission effect and leave an arrival advantage unresolved for the short-block protocol. [Verified short-block outcome ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2716-north-matched-shorter-commitment-summary-20261206)

![Matched east-phase admission](../../../runs/v2718_north_admission_paper/drive/NORTH_EAST_ADMISSION.svg)

**Figure 9.** The left panel reports the clearance bounds for the same 80-step proposal and full brake. The right panel reports the motion selected at the same measured state. [Complete north comparison and assignment ledger](../../PHASE_NORTH_DYNAMIC_SHORTER_PAIRED_CLAIMS_20261206.md)

In the 2,100-step setting, the east-phase full and axis-only arms used the same native proposal at step 4,300 after reproducing state, control, contact and lidar. Their predicted poses and controls agreed for the 400-step candidate and complete brake. The periodic-history envelope gave a 0.247432 m actor clearance lower bound, which admitted the candidate. The axis-only envelope gave 0.180065 m, so that arm accepted a 160-step candidate. The first realized control difference occurred at step 4,501. Full RP-CCR reached the strict stopped goal at 0.335 m and 0.037 rad. The axis-only arm safely stopped 5.976 m from the goal. The respective search workloads were eight calls and 536 expansions, and six calls and 574 expansions, under the same ceilings. In the west phase, both variants had identical recorded states, controls, contacts and lidar. Each ended 5.982 m from the goal after safety refusal. These are phase-specific paired outcomes on the same layout. [East full archive](https://github.com/frank8763/phase-/releases/tag/phase-v2719-north-mid-commitment-east-rp-ccr-20261206) · [East axis-only archive](https://github.com/frank8763/phase-/releases/tag/phase-v2719-north-mid-commitment-east-rp-ccr-axis-20261206) · [West full archive](https://github.com/frank8763/phase-/releases/tag/phase-v2719-north-mid-commitment-west-rp-ccr-20261206) · [West axis-only archive](https://github.com/frank8763/phase-/releases/tag/phase-v2719-north-mid-commitment-west-rp-ccr-axis-20261206)

The registered intermediate wave used a 2,100-step maximum. Its ten slots yielded 1 strict arrivals, 7 safety refusals, 2 bounded nonarrivals, 0 technical censors and 0 unexecuted slots. All outcomes remain in the denominator for this setting. The 800, 2,100 and 3,400-step caps are development settings on the same layout. [Commitment sensitivity and per-phase evidence](../../PHASE_NORTH_COMMITMENT_SENSITIVITY_20261207.md)

![Intermediate-cap paired history ablation](../../../runs/v2724_north_mid_restored_figure/drive/NORTH_MID_ABLATION.svg)

**Figure 10.** At the matched east state, periodic history admits the shared 400-step proposal followed by the full brake. The terminal-distance panel shows both phase-specific pairs. A strict arrival additionally requires the heading, stopped-speed and audit checks.

For the matched 400-step request at step 4,300, both forecast variants cleared the actor floor during motion (1.138115 m and 1.071941 m). During the complete 2,200-step brake, the full variant's bound was 0.247432 m and the axis-only bound was 0.180065 m. Their shared pose and control hashes were exact. The full variant's braking estimate cleared the original threshold and the axis-only arm admitted its shorter 160-step candidate. The original outcomes remain one strict arrival and one safety refusal. [Shifted-west north segment evidence](https://github.com/frank8763/phase-/releases/tag/phase-v2847-shifted-west-arrival-segments-segments-20261206)

### 6.9 Transfer to an independent east layout

The east layout uses a vertical actor in a different opening geometry. Both phases met the preregistered geometry and stationary gates. Three other prospective layouts each lacked one phase witness in the original 0–40 s screen. The ten east slots yielded zero strict arrivals, seven safety refusals and three bounded nonarrivals, with zero technical censors and zero unexecuted slots. Both RP-CCR configurations followed identical trajectories in the positive phase. In the negative phase, periodic history admitted the shared five-step candidate at measured step 3,880, with a clearance lower bound of 0.252 m. The axis-only bound of 0.241 m refused that candidate under the same complete-brake gate. The full arm stopped about 0.010 m closer than the ablation and both remained short of the goal. Negative-phase RPP stopped 0.570 m from the goal after its last native reply requested reverse motion outside the registered forward command range. The full RP-CCR arm stopped 5.977 m from the goal in that phase. [Two-layout results and archive ledger](../../PHASE_DYNAMIC_LAYOUT_TRANSFER_20261207.md)

Re-evaluating the final refused RP-CCR proposal at each measured east stopping state yielded no candidate meeting both the full-brake certificate and the 0.005 m progress criterion. This diagnostic held the archived native proposals fixed and used the recorded causal measurements through the complete stop. [Verified saved-proposal diagnostic](https://github.com/frank8763/phase-/releases/tag/phase-v2736-east-saved-postbrake-screen-readout-20261206)

![Stopped goal distances in the independent dynamic layouts](../../../runs/v2735_dynamic_layout_transfer_readout/drive/DYNAMIC_LAYOUT_TRANSFER.svg)

**Figure 11.** Circles indicate strict stopped arrivals, squares indicate safety refusals and diamonds indicate bounded nonarrivals. The dashed line is the positional component of the strict arrival gate.

### 6.10 Supplemental layouts and equal-budget ablations

The south, west and north offset layouts were registered separately from the earlier north and east study. All six phases had an audited shared 2,200-step stationary prefix and a separately audited moving reference. The original 2,100-step commitment limit, 2,200-step brake and common forward permission checks apply. Each native proposer uses its declared interface and work ceiling. The RP-CCR ablation shares the full method's proposer, work limits and measured input and removes the periodic-history intersection.

Across the 30 registered slots there were 8 strict arrivals, 19 safety refusals, 3 bounded nonarrivals, 0 technical censors and 0 unexecuted slots. Two phases share each layout.

| Layout | Slots | Strict arrival | Safety refusal | Bounded nonarrival | Technical censor | Unexecuted |
|---|---:|---:|---:|---:|---:|---:|
| South | 10 | 3 | 7 | 0 | 0 | 0 |
| West | 10 | 3 | 6 | 1 | 0 | 0 |
| North offset | 10 | 2 | 6 | 2 | 0 | 0 |

| Method | Slots | Strict arrival | Safety refusal | Bounded nonarrival | Technical censor | Unexecuted |
|---|---:|---:|---:|---:|---:|---:|
| RP-CCR | 6 | 3 | 3 | 0 | 0 | 0 |
| Axis-only RP-CCR | 6 | 2 | 4 | 0 | 0 | 0 |
| RPP | 6 | 3 | 3 | 0 | 0 | 0 |
| DWA | 6 | 0 | 5 | 1 | 0 | 0 |
| MPPI | 6 | 0 | 4 | 2 | 0 | 0 |

The paired contrasts below concern strict stopped arrival. Dispositions and terminal distances for each individual arm are available in the evidence ledger.

| Layout and phase | Full RP-CCR arrival difference vs axis-only | First differing control step | Identical-input admission change |
|---|---:|---:|---|
| North offset, positive | +0 | — | — |
| North offset, negative | +1 | 3881 | Step 3,800, 0.305 m vs 0.222 m |
| South, positive | +0 | — | — |
| South, negative | +0 | — | — |
| West, positive | +0 | — | — |
| West, negative | +0 | — | — |

![Stopped goal distances in the three supplemental layouts](figures/supplemental_dynamic_transfer.svg)

**Figure 12.** Circles show strict stopped arrival, squares show safety refusal and diamonds show bounded nonarrival. The vertical marker is the 0.45 m position component of the strict stopped-arrival rule. The figure leaves unavailable terminal distances blank.

These counts describe the registered development layouts and interfaces. The two phases in each layout are paired observations. The available results do not establish a ranking across unseen environments. [Supplemental evidence ledger](../../PHASE_SUPPLEMENTAL_DYNAMIC_TRANSFER_20261207.md) · [Supplemental reproduction inventory](SUPPLEMENTAL_DYNAMIC_REPRODUCIBILITY_20261207.md)

In the negative phase of the north offset layout, the full and axis-only variants evaluated the same 160-step motion from the measured state at step 3,800. Predicted vehicle pose and control sequences matched. Both actor clearance bounds exceeded the threshold during motion (0.691191 m and 0.685771 m, respectively). Over the complete 2,200-step brake, the full variant cleared the threshold and the axis-only variant fell below it (0.305151 m and 0.221693 m). The axis-only variant admitted the shorter 80-step request with a braking bound of 0.262790 m. The original full arm reached the strict stopped goal and the axis-only arm ended in safety refusal. RPP also reached the goal in this phase. The segment readout localizes the matched admission difference within this measured pair. [North offset segment evidence](https://github.com/frank8763/phase-/releases/tag/phase-v2845-offset-north-arrival-segments-segments-20261206)

### 6.11 Certified speed selection on known layouts

The speed-selection rule preserves the admitted 0.08 m/s request and checks one additional 0.10 m/s alternative at the measured root with the same requested curvature and duration. The faster request is used only when its complete 2,200-step brake passes the original gates, its predicted progress improves by at least 0.005 m and any predicted pose goal is preserved. Full and axis-only RP-CCR share the same native proposer and additional certificate allowance.

The twelve development slots yielded 5 strict arrivals, 7 safety refusals, 0 bounded nonarrivals, 0 technical censors and 0 unexecuted slots. The branches reuse the previously measured layouts and initial tapes. The original comparison denominators remain intact.

Strict stopped arrival across the six paired phases is compared below.

| Comparator | Full RP-CCR only | Comparator only | Both | Neither | Unavailable |
|---|---:|---:|---:|---:|---:|
| Adaptive axis-only RP-CCR | 1 | 0 | 2 | 3 | 0 |
| Original RPP | 0 | 0 | 3 | 3 | 0 |

| Layout and phase | Adaptive RP-CCR steps | Original RP-CCR steps | Original RPP steps | Adaptive / original RP-CCR / RPP distance (m) |
|---|---:|---:|---:|---:|
| North offset, negative | 7,560 | 8,860 | 7,500 | 0.268 / 0.352 / 0.238 |
| South, negative | 7,560 | 8,860 | 7,500 | 0.360 / 0.422 / 0.326 |
| West, positive | 7,160 | 8,780 | 7,500 | 0.256 / 0.357 / 0.165 |

The step differences describe simulated motion time. The additional proof counts disclose the extra decision work. The evidence supports a descriptive comparison on these layouts. [Speed-selection outcomes and reproduction inventory](CERTIFIED_SPEED_DEVELOPMENT_20261207.md) · [Matched admission evidence](SPEED_ADMISSION_EVIDENCE_20261207.md)

### 6.12 Continuation after stationary observation refresh

In the north offset positive phase, the original stopped-root screen at native step 6,100 yielded no eligible forward request. Its certified stationary brake allowed 2,200 additional steps with zero forward and yaw requests. Independent audit reconstructed all 440 added lidar packets and verified the original safety reserve. At step 8,300, full RP-CCR, RPP, DWA and MPPI each had an eligible forward request. Axis-only RP-CCR rejected the same native reply considered by the full arm. The shared 80-step request had actor clearance bounds of 0.294877 m and 0.211561 m, respectively, on opposite sides of the original 0.24353421020226934 m prediction floor.

The protocol required each arm to reproduce the same measured prefix through step 8,300 and check its archived first reply against the frozen root and initial brake proof. At later roots each arm used live native replies and its own causal measurements. The original physical, actuator, contact, self and full-brake gates applied throughout. Each recorded continuation was subject to exact full-state replay and independent causal and reserve audit.

Full RP-CCR was the only strict arrival in this five-arm development comparison. Two arms safely refused and two stopped without arrival under the registered bounds. All five slots have audited terminal outcomes.

| Method | Outcome | New motion steps | New wait steps | Stopped distance (m) | Reused / live replies |
|---|---|---:|---:|---:|---:|
| RP-CCR | Strict arrival | 7,180 | 0 | 0.376 | 1 / 4 |
| RP-CCR-AXIS | Safety refusal | 0 | 2,000 | 6.014 | 1 / 4 |
| RPP | Bounded nonarrival | 6,300 | 0 | 0.648 | 1 / 3 |
| DWA | Safety refusal | 335 | 0 | 5.927 | 1 / 6 |
| MPPI | Bounded nonarrival | 160 | 0 | 6.005 | 4 / 12 |

RPP's final native reply requested reverse motion at 0.05 m/s, outside the disclosed forward domain. At the three recorded approach roots, none of the 21 predictions using the registered duration bank met both pose gates. The closest eligible prediction reached 0.442 m with a 0.239 rad heading error. MPPI returned twelve zero commands at its second continuation root. These terminations preserve the observed behavior of the registered native interfaces. [RPP terminal commitment evidence](REFRESHED_RPP_TERMINAL_EVIDENCE_20261207.md)

![Measured distance and clearance after the refreshed common root](figures/north_offset_refreshed_root.svg)

**Figure 13.** The time origin is the shared refreshed state. Dashed traces are the final 2,200-step brake. Circles indicate strict arrival, squares safety refusal and diamonds bounded nonarrival. Only independently verified terminal tapes are drawn. Strict arrival also requires the original heading and stopped-speed conditions.

The continuation was registered after observing the initial screen on this known layout and phase. These results describe performance conditional on the tested intervention and shared history. The refresh jointly advances actor time and updates the observation history. Motion-step counts measure simulated plant time. [Refreshed-root evidence and reproduction inventory](REFRESHED_ROOT_REPRODUCIBILITY_20261207.md)

### 6.13 West stop continuation and south refresh transfer

At the west negative stop, the original forecasts admitted the standalone brake. The initial screen found one 80-step eligible MPPI request. The five arms were assigned the original measured 6,025-step prefix and first native replies. The registered policy allowed up to four 500-step stationary waits before first motion, provided a full brake certificate was available. The west continuation used no added shared refresh.

The west ledger contains 2 strict arrivals, 3 safety refusals, 0 bounded nonarrivals, 0 technical censors and 0 unexecuted slots.

| Method | Outcome | Motion steps | Wait steps | Stopped distance (m) | Reused / live replies |
|---|---|---:|---:|---:|---:|
| RP-CCR | Strict arrival | 7,100 | 1,500 | 0.440 | 1 / 7 |
| RP-CCR-AXIS | Safety refusal | 80 | 1,500 | 6.022 | 1 / 3 |
| RPP | Strict arrival | 6,600 | 1,500 | 0.340 | 1 / 6 |
| DWA | Safety refusal | 7,880 | 1,500 | 1.970 | 1 / 14 |
| MPPI | Safety refusal | 80 | 0 | 6.070 | 4 / 0 |

The equal-budget RP-CCR arms share 7,605 exact recorded samples and 25 identical-input candidate requests. Their first realized control difference is at step 7,606. At step 7,525, the same 400-step request produced actor clearance bounds of 0.289267 m for full RP-CCR and -0.030747 m for axis-only. The audit found one admission change over the matched candidate set.

![Measured distance and clearance after the west common stop](figures/west_negative_stop_continuation.svg)

**Figure 14.** Solid traces show measured continuation and any initial waits. Dashed traces show the final 2,200-step brake. Circles denote strict arrival, squares safety refusal and diamonds bounded nonarrival. A position pass requires the remaining original heading and stopped-speed checks for strict arrival.

At the independently archived south positive stop, the original two forecasts admitted the same 2,200-step standalone brake and the four native interfaces yielded no eligible forward request. The single zero-speed refresh added 2,200 steps. All 8,300 recorded steps replayed exactly and the minimum physical clearance was 0.303 m. The recovered independent causal audit reproduced 440 added lidar packets. At the refreshed endpoint the original interface screen made 4 native calls. Eligible requests were observed for RP-CCR, RP-CCR-AXIS, RPP, DWA, MPPI.

The west and south results apply to their registered development stops. The shared stationary intervention at south advances actor time and changes causal observation history together. [West and south reproduction inventory](WEST_SOUTH_STOP_REPRODUCIBILITY_20261207.md)

### 6.14 South full continuations and west timing and speed follow-ups

The south continuations shared the same step-8,300 measured refreshed root described in §6.13. The original screen admitted forward requests in all five arms. Every arm checked its archived first reply against the measured observation and initial brake proof. Subsequent decisions used the arm's own causal measurements and registered native interface.

The five south assignments yielded 2 strict arrivals, 0 safety refusals, 3 bounded nonarrivals, 0 technical censors and 0 unexecuted slots.

| Method | Outcome | Motion steps | Wait steps | Stopped distance (m) | Reused / live replies |
|---|---|---:|---:|---:|---:|
| RP-CCR | Strict arrival | 7,260 | 0 | 0.396 | 1 / 5 |
| RP-CCR-AXIS | Strict arrival | 7,260 | 0 | 0.390 | 1 / 4 |
| RPP | Bounded nonarrival | 6,300 | 0 | 0.602 | 1 / 3 |
| DWA | Bounded nonarrival | 5,890 | 0 | 2.179 | 1 / 11 |
| MPPI | Bounded nonarrival | 800 | 0 | 5.957 | 1 / 14 |

The equal-budget RP-CCR arms share 8,469 exact recorded samples and four identical-input candidate requests. Their first realized control difference is at step 8,470. At step 8,300, the same 400-step request produced actor clearance bounds of 0.296679 m for full RP-CCR and 0.006566 m for axis-only. This request was the sole admission change in the matched candidate set. Both arms arrived with the same motion count.

![Measured distance and clearance after the common south refreshed root](figures/south_positive_refresh_continuation.svg)

**Figure 15.** Simulated time starts at the common south refreshed root. Dashed traces show the complete final 2,200-step brake. The terminal symbols and clearance references use the conventions of Figure 14.

The west speed rule added at most one complete 0.10 m/s certificate at each originally admitted 0.08 m/s request. Each method retained the original safety tests and the same per-request allowance.

| Certified-speed arm | Outcome | Motion steps | Wait steps | Stopped distance (m) | Extra proofs / used |
|---|---|---:|---:|---:|---:|
| RP-CCR | strict arrival | 5,800 | 1,500 | 0.352 | 5 / 5 |
| RP-CCR-AXIS | safety refusal | 80 | 1,500 | 6.022 | 1 / 0 |

The original west RPP arm used 6,600 motion steps and stopped at 0.340 m. The speed arms are a separate development comparison on this measured stop.

The MPPI follow-up used the exact west step-7,525 departure state shared by the four original waiting arms. Its first attempt ended at zero physical steps because of a path binding error. The repaired entry recorded 1,520 motion steps and a complete 2,200-step brake, with an observed safety refusal 5.922 m from the goal. All 11,245 steps replayed exactly. The causal audit of that tape subsequently reconstructed every decision byte and verified 2,250 lidar packets and five authority spans. Both technical censors remain in the record. The original five-arm results and this conditional continuation have separate denominators. [West MPPI audit](WEST_MPPI_SEALED_CAUSAL_AUDIT_20261207.md)

At the three recorded south RPP forward decisions, 18 of 21 duration alternatives passed the full brake and progress tests. None reached the predicted strict terminal pose. The closest eligible predicted stop was 0.455 m from the goal. The analogous north screen also found zero strict predicted pose goals. These saved-state predictions cover the archived replies and supply no additional whole-course trials. [North and south RPP duration screen](SOUTH_RPP_TERMINAL_EVIDENCE_20261207.md)

These continuations apply to the measured roots and registered interfaces. The recorded changes in waiting and motion modify the actor phase seen by subsequent decisions. The original west, south and north allocations remain available as distinct development ledgers. [Reproduction inventory for the follow-up comparisons](REFRESHED_COMPARISON_REPRODUCIBILITY_20261207.md)

### 6.15 Static offset-opening pairs with a shorter commitment

The four registered opening layouts used the same measured reset, noisy first lidar packet, public route and goal within each map. The original bank allowed up to 3,400 motion steps per commitment. The follow-up capped each method at 1,600 steps and kept the original full 2,200-step brake, physical and prediction thresholds, method-specific query limits and separate physical and causal audits. The V2789 setup failed before any child ran. V2790 executed its unused shorter-bank assignments under the original deadline.

| Commitment bank | Strict arrivals | Safety refusals | Bounded nonarrivals | Technical censors | Unexecuted |
|---|---:|---:|---:|---:|---:|
| Original | 1 | 0 | 1 | 1 | 13 |
| 1,600-step cap | 4 | 2 | 10 | 0 | 0 |

The original south DWA run completed braking and replayed 14,585 steps exactly. Its causal audit recorded a minimum reserve of −0.000661 m during the 2,100-step segment starting at step 10,200 and the original arm remains a technical censor. A saved-input screen admitted the 1,600-step prediction with a complete brake and recorded positive reserve on the measured movement prefix. The shorter-bank trajectories use their own physical executions.

| Baseline | RP-CCR only arrived | Baseline only arrived | Both arrived | Neither arrived | Pair unavailable |
|---|---:|---:|---:|---:|---:|
| RPP | 2 | 0 | 1 | 1 | 0 |
| DWA | 3 | 0 | 0 | 1 | 0 |
| MPPI | 3 | 0 | 0 | 1 | 0 |

![Stopped distance for the four static opening comparisons](figures/static_offset_opening_pairs.svg)

**Figure 16.** Measured stopped distances for audited shorter-bank arms. The dashed line marks the 0.45 m goal-distance component. Strict arrival also requires the registered heading, stopped-speed and audit gates. All four layouts were used in development. The method counts describe the declared systems on these fixed maps. [Static comparison reproduction inventory](STATIC_OPENING_PAIRS_REPRODUCIBILITY_20261207.md)

The separate east terminal follow-up screened the same twelve arcs at both audited near-goal nonarrivals. The screen selected a 160-step forward correction for RP-CCR, while none of the RPP predictions met the strict pose gate. Reproducing the 11,240-step RP-CCR prefix and executing the selected arc with a full brake produced an independently audited strict arrival at 0.253 m and 0.103 rad. The combined 13,600-step record replayed exactly. The initial causal audit failed at an import, and the saved-tape audit completed the causal check. The original four-map outcomes and the technical censor remain in their ledgers. [East terminal correction and audit](EAST_STATIC_FORWARD_CORRECTION_20261207.md)

### 6.16 East dynamic continuation from a refreshed stop

The original east positive stop at step 6,055 admitted a standalone brake. The stationary refresh added 2,200 zero-request steps and 440 causal lidar packets. All 8,255 steps replayed exactly with independent physical and causal audits. The first endpoint screen stopped before any native query because of an output-path error. V2797 completed that screen at the same sealed endpoint. All four native methods returned an eligible forward request. The axis-only RP-CCR arm refused the shared RP-CCR reply.

The five registered continuations each reproduced the same measured prefix and bound the saved initial observation, route cursor, native reply and brake proof. Later decisions used live causal observations and replies within the registered budgets. The whole vehicle controls, contacts, self-clearance, actuator tracking, full-state replay and causal reserve were audited for each terminal outcome.

The five conditional slots yielded one strict arrival, three safety refusals and one bounded nonarrival. There were zero technical censors and zero unexecuted assignments.

| Method | Outcome | Motion steps | Wait steps | Stopped distance (m) | Heading error (rad) | Reused / live replies |
|---|---|---:|---:|---:|---:|---:|
| RP-CCR | Bounded nonarrival | 7,340 | 0 | 0.309 | 0.1552 | 1 / 5 |
| RP-CCR-AXIS | Safety refusal | 0 | 2,000 | 6.006 | 0.0334 | 1 / 4 |
| RPP | Strict arrival | 7,100 | 0 | 0.397 | 0.0278 | 1 / 3 |
| DWA | Safety refusal | 160 | 0 | 5.980 | 0.0290 | 1 / 1 |
| MPPI | Safety refusal | 400 | 0 | 5.979 | 0.0392 | 7 / 12 |

The first identical 80-step request had actor clearance bounds of 0.271808 m with periodic history and 0.198523 m with axis cells. The request, predicted controls, pose and static bound matched. Only the periodic-history forecast admitted it at the 0.243534 m prediction floor.

RPP reached the strict goal in 7,100 simulated motion steps. Full RP-CCR stopped at 0.309 m with 0.1552 rad heading error, beyond the 0.15 rad limit. RPP used 240 fewer motion steps. In the north offset refreshed comparison in §6.12, full RP-CCR alone reached the strict goal.

![Measured distance and clearance after the east refreshed stop](figures/east_positive_refreshed_root.svg)

**Figure 17.** Measured goal distance and clearance after the shared root. Dashed segments show the complete 2,200-step brake. The distance threshold is one component of strict arrival. The terminal markers follow Figure 13.

The east comparison was registered after the stopped-root screen on a known layout. Stationary refresh advances actor time and changes the available observations together. The result supports a local admission contrast under an equal RP-CCR budget. Overall method ranking remains unresolved. [East reproduction inventory](EAST_DYNAMIC_REFRESH_REPRODUCIBILITY_20261207.md)

A separate terminal follow-up applied the original 0.50 m screening band to all five outcomes. The full RP-CCR stop was the only eligible nonarrival. Seven of eight original forward arcs met the predicted strict pose gate with a complete brake. The selected 320-step arc at 0.06 m/s was tested once after exact reproduction of the 17,795-step prefix. It produced a conditional strict arrival at 0.264 m and 0.0967 rad after the full 2,200-step brake. All 20,315 steps replayed exactly and both independent audits passed. The original V2798 comparison retains RPP as the only strict arrival. The correction identifies a recoverable terminal-pose failure in this recorded run. [East terminal correction and audit](EAST_DYNAMIC_REFRESH_REPRODUCIBILITY_20261207.md#conditional-terminal-correction)

### 6.17 Static and dynamic references in a new staggered opening

Of four registered staggered-opening designs, the north layout passed the 0.30 m initial geometry screen and admitted a forward route with a 0.401 m continuous clearance lower bound. The three other designs were refused at the initial geometry screen. In the north layout the static reference executed 11,500 motion steps and a 2,200-step brake. It reached the strict stopped goal at 0.346 m and 0.119 rad.

The dynamic geometry screen evaluated integer departure delays from 0 to 96 s in two opposite actor phases using the registered route and brake. Both phases passed the geometry screen at 20 and 68 s. The first common witness after the initial 22 s stationary interval was 68 s. At that delay the phase-specific geometry bounds were 0.413 and 0.256 m. The measured controller used causal inputs and evaluated the complete brake at each decision.

| Reference | Phase | Terminal outcome | Stopped distance (m) | Minimum measured clearance (m) | Exactly replayed steps |
|---|---|---|---:|---:|---:|
| Static | No actor | Strict arrival | 0.345647 | 0.406970 | 13,700 |
| Dynamic, 22 s | Positive | Safety refusal | 6.317704 | 0.415353 | 5,885 |
| Dynamic, 22 s | Negative | Safety refusal | 6.300204 | 0.415353 | 5,920 |
| Dynamic, 68 s | Positive | Safety refusal | 6.300689 | 0.415339 | 10,520 |
| Dynamic, 68 s | Negative | Safety refusal | 6.315230 | 0.361464 | 10,490 |

![Departure geometry and measured reference outcomes in the north staggered opening](figures/north_staggered_references.svg)

**Figure 18.** The registered geometry screen found two common departure witnesses across the 97 tested delays. The measured 22 s and 68 s dynamic references in both phases completed full braking after a motion certificate refusal. The dashed line in panel (b) marks the positional component of strict arrival. [North staggered reference evidence and reproduction inventory](NORTH_STAGGERED_REFERENCE_REPRODUCIBILITY_20261207.md)

The original 22 s wave retains one technical censor and one unexecuted slot. The follow-up independently audited the saved positive-phase tape and executed the unused negative-phase slot. The five audited references in the table add zero method outcomes and zero formal assignments. At 68 s the two eventual refusals occurred at native steps 8,320 and 8,290. The predicted actor clearance during the candidate brake fell short of the 0.243534 m floor by 0.359 mm and 1.937 mm in the positive and negative phases, respectively. The static and actor bounds during the proposed motion and the static bounds during the brake all exceeded the floor. Each controller completed its retained certified brake.

At each saved refusal state, a matched certificate diagnostic reconstructed the original axis-cell forecast and then intersected those same cells with the periodic-history interval. The variants evaluated the same five-step request, vehicle pose and control profile and full 2,200-step brake with one production prediction per variant. In the positive phase the actor braking bound increased from 0.243175 to 0.302724 m and the candidate passed the original admission gate. In the negative phase both variants returned 0.241597 m and the candidate remained refused. Both forecast variants covered the actor throughout the evaluated horizon at both roots. The diagnostic adds two saved-input comparisons and zero executed vehicle steps. [Matched certificate readout](https://github.com/frank8763/phase-/releases/tag/phase-v2817-staggered-same-input-brake-readout-20261206)

A supplementary positive-phase reference reproduced the original measured prefix through step 8,320 and admitted the first request with the same periodic-history proof. Thirteen consecutive five-step requests added 65 motion steps. At step 8,385 the next request's actor braking clearance was 0.236934 m, 6.600 mm below the original threshold. Its motion bounds and static braking bound remained above the threshold. The controller completed the retained 2,200-step brake and stopped 6.260 m from the goal, 0.041 m closer than the archived positive-phase reference. All 10,585 steps replayed exactly. The independent audits confirmed zero actor coverage gap, actuator error and bad contacts. This result measures the extra motion at one recorded state and phase. [Bounded continuation evidence](https://github.com/frank8763/phase-/releases/tag/phase-v2819-staggered-periodic-reference-continuation-positive-physical-20261206)

![Actor braking clearance along the measured positive-phase continuation](figures/north_staggered_periodic_continuation.svg)

**Figure 19.** Each point shows clearance relative to the original prediction threshold for the next five-step request and full predicted brake. The trace starts at the matched refusal root and ends at the next safety refusal. The plotted clearances are predictions logged during the physical simulation.

At the two fully stopped V2813 endpoints, a shared native proposal screen tested four controllers and the equal-budget RP-CCR forecast ablation. Both forecast variants gave standalone actor braking bounds of 0.186564 m in the positive phase and 0.208372 m in the negative phase. Both values fell below the original floor. All ten screening slots yielded a refusal and none produced an eligible departure. Each phase used 15 new native calls across the four frontends and reused the first RP-CCR reply for the ablation. The screen adds zero executed navigation assignments and identifies a braking constraint shared by the tested configurations at these two states. [Stopped-root screening ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2822-staggered-native-screen-entry-recovery-summary-20261206)

An offline geometry check held each measured terminal pose fixed and evaluated the saved actor motion over the next 22 s. The minimum actor clearance lay between 0.231237 and 0.231405 m in the positive phase and between 0.255318 and 0.255485 m in the negative phase, with endpoints rounded. Both exceed the physical clearance floor. The causal brake check uses a 0.042 m deduction for geometry and timing. Subtracting this amount from even the upper end of each fixed-pose interval gives values below the prediction floor. The geometry check used the saved actor law for evaluation only and omitted vehicle drift during a brake.

#### Four-method static comparison

The four static methods shared the measured reset, first noisy lidar packet, public map, forward route, footprint and motion bank of 1,600, 800, 400, 160, 80 and five steps. All four completed the full 2,200-step brake and passed exact full-state replay and independent physical, causal and trajectory audits. Across the four runs, 32,560 native steps replayed exactly, the minimum measured clearance was 0.272 m and no bad contacts were recorded.

| Method | Outcome | Motion steps | Stopped distance (m) | Heading error (rad) |
|---|---|---:|---:|---:|
| RP-CCR | Strict arrival | 8,560 | 0.393303 | 0.137870 |
| RPP | Bounded nonarrival | 7,360 | 0.167610 | 0.322032 |
| DWA | Bounded nonarrival | 1,600 | 7.023082 | 0.031558 |
| MPPI | Safety refusal | 6,240 | 6.536102 | 0.123432 |

RP-CCR was the only strict arrival in this four-slot static development comparison. RPP stopped closer to the goal but exceeded the 0.15 rad heading limit. There were zero technical censors, zero unexecuted slots and zero new formal assignments. This comparison establishes the observed difference on the registered layout. [Four-method static outcome ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2814-staggered-static-four-methods-summary-20261206)

#### Saved-root terminal screen

The only V2814 nonarrival inside the registered 0.50 m terminal analysis band was the RPP stop at native step 9,560. The saved vehicle tape, controls, contacts, lidar and full audits were verified before prediction. A standalone brake was admitted with a predicted static lower bound of 0.308081 m. The twelve registered arcs then used the unchanged 0.243534 m prediction floor, the 0.45 m and 0.15 rad strict stopped-pose gate, and a complete 2,200-step brake.

| Arc family | Candidate durations (native steps) | Admitted arcs | Predicted strict-pose arcs | Selected arc |
|---|---:|---:|---:|---:|
| Forward, +0.04 m/s | 160, 320, 480, 640 | 0/4 | 0/4 | — |
| Reverse, −0.04 m/s | 160, 320, 480, 640 | 4/4 | 0/4 | — |
| Forward, +0.06 m/s | 160, 320, 480, 640 | 0/4 | 0/4 | — |
| Total | 12 | 4/12 | 0/12 | — |

No candidate met both components of the predicted strict pose gate. The forward and signed selection sets were empty, so this saved-root screen produced no continuation recommendation. It adds zero vehicle integration steps, native queries, physical replay steps and formal assignments. The original RPP outcome remains a bounded nonarrival in the V2814 four-method denominator. [Saved-root screen and independent Release](https://github.com/frank8763/phase-/releases/tag/phase-v2834-staggered-terminal-readback-screen-readout-20261206)

#### Four-method dynamic comparison and RP-CCR forecast ablation

The two opposite actor phases on this staggered layout each supplied the same recorded 2,200-step stationary prefix to RP-CCR, RPP, DWA and MPPI, with one additional axis-only RP-CCR arm per phase. The arms within each phase shared the signed forward route, public geometry and motion bank. RP-CCR and its ablation used the same native proposer and work ceilings. The ablation removed the periodic-history intersection. The common limits were 24 decisions, 24,000 new motion steps, the 0.243534 m prediction floor, the 0.15 m measured-clearance floor and a 2,200-step brake.

The eight four-method slots yielded one strict arrival, three safety refusals and four bounded nonarrivals. The ten slots including the forecast ablation yielded two strict arrivals, four safety refusals and four bounded nonarrivals. Both phase comparisons and both ablation pairs are complete, with zero technical censors or unexecuted slots in the reconciled ledger. The original V2824 ledger retains one technical censor and nine unexecuted slots. V2825 audited the saved positive RP-CCR tape, establishing its safety refusal without a new run. V2826 used the original unused slots under the same cutoff. The geometry, reference and static experiment denominators are unchanged.

| Phase | Method | Outcome | Motion steps | Stopped distance (m) | Minimum measured clearance (m) |
|---|---|---|---:|---:|---:|
| Positive | RP-CCR | Safety refusal | 1,095 | 6.343523 | 0.334766 |
| Positive | RP-CCR (axis only) | Safety refusal | 1,090 | 6.348670 | 0.337128 |
| Positive | RPP | Safety refusal | 865 | 6.359485 | 0.312779 |
| Positive | DWA | Bounded nonarrival | 2,100 | 6.975448 | 0.423127 |
| Positive | MPPI | Bounded nonarrival | 4,200 | 6.782689 | 0.424045 |
| Negative | RP-CCR | Strict arrival | 8,620 | 0.349276 | 0.414227 |
| Negative | RP-CCR (axis only) | Strict arrival | 8,625 | 0.346166 | 0.414227 |
| Negative | RPP | Safety refusal | 905 | 6.323582 | 0.353379 |
| Negative | DWA | Bounded nonarrival | 2,100 | 6.975448 | 0.423127 |
| Negative | MPPI | Bounded nonarrival | 8,480 | 6.367535 | 0.316641 |

For the 10 audited arms, the complete brakes and 82,080 replayed vehicle steps passed the physical and causal checks. Zero bad contacts, actor coverage gaps and actuator errors were recorded. These are development outcomes from two phases of one geometry.

![Stopped outcomes in the two dynamic north staggered phases](figures/north_staggered_dynamic.svg)

**Figure 20.** Stopped goal distances by phase and method. Circles mark strict arrivals, squares mark safety refusals and diamonds mark bounded nonarrivals. The dashed line marks the 0.45 m position component of the strict goal. Strict arrival also requires the original heading and rest gates.

Among the four controller systems, RP-CCR was the only strict arrival in the negative phase. All four stopped short in the positive phase. The three baseline contrasts therefore share the same two phase observations.

Positive phase. The full and axis-only arms share 3,290 exact vehicle steps, including state, controls, contacts and lidar. Of 91 matched requests, the actor bound was higher in the full arm for 45, higher in the axis-only arm for 0 and equal to within 10⁻¹² m for 46. The arms used 15 and 14 native calls and 993 and 931 expansions respectively under the same ceilings.

At step 3,290, the same 5-step request and full brake gave actor bounds of 0.243744 and 0.242913 m. The full arm passed the prediction gate. The comparison at this root holds the measured history, native proposal, requested action and predicted vehicle poses and controls fixed.

Negative phase. The full and axis-only arms share 3,275 exact vehicle steps, including state, controls, contacts and lidar. Of 13 matched requests, the actor bound was higher in the full arm for 7, higher in the axis-only arm for 0 and equal to within 10⁻¹² m for 6. The arms used 8 and 10 native calls and 363 and 493 expansions respectively under the same ceilings.

At step 3,160, the same 160-step request and full brake gave actor bounds of 0.245382 and 0.217662 m. The full arm passed the prediction gate. The comparison at this root holds the measured history, native proposal, requested action and predicted vehicle poses and controls fixed.

Both RP-CCR configurations safely refused in the positive phase. The full configuration stopped 0.005147 m closer to the goal. Both reached strict arrival in the negative phase, where the axis-only configuration stopped 0.003110 m closer.

The matched clearance comparisons support phase-specific effects of the forecast intersection. The two phases share one development layout. The comparison supplies no population-level estimate of method superiority. [Reproduction inventory](NORTH_STAGGERED_REFERENCE_REPRODUCIBILITY_20261207.md)

### 6.18 Dynamic outcomes at the 2,100-step commitment limit

The six comparisons below used two registered actor phases per layout and a 2,200-step stationary prefix. Each method was assigned both phases. The shared motion bank had a 2,100-step maximum and the original complete brake. Each row describes one registered layout and its own controller adaptations.

| Layout | RP-CCR | Axis-only RP-CCR | RPP | DWA | MPPI | Safety refusals | Bounded nonarrivals | Technical censors | Unexecuted |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [North, shifted west](https://github.com/frank8763/phase-/releases/tag/phase-v2723-north-commitment-continuation-paper-readout-20261206) | 1/2 | 0/2 | 0/2 | 0/2 | 0/2 | 7 | 2 | 0 | 0 |
| [East](https://github.com/frank8763/phase-/releases/tag/phase-v2734-east-dynamic-paired-transfer-summary-20261206) | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 7 | 3 | 0 | 0 |
| [South](https://github.com/frank8763/phase-/releases/tag/phase-v2746-south-dynamic-paired-transfer-summary-20261206) | 1/2 | 1/2 | 1/2 | 0/2 | 0/2 | 7 | 0 | 0 | 0 |
| [West](https://github.com/frank8763/phase-/releases/tag/phase-v2747-west-dynamic-paired-transfer-summary-20261206) | 1/2 | 1/2 | 1/2 | 0/2 | 0/2 | 6 | 1 | 0 | 0 |
| [North, offset](https://github.com/frank8763/phase-/releases/tag/phase-v2748-north-offset-dynamic-paired-transfer-summary-20261206) | 1/2 | 0/2 | 1/2 | 0/2 | 0/2 | 6 | 2 | 0 | 0 |
| [North, staggered](https://github.com/frank8763/phase-/releases/tag/phase-v2827-staggered-dynamic-readout-20261206) | 1/2 | 1/2 | 0/2 | 0/2 | 0/2 | 4 | 4 | 0 | 0 |

Method columns count strict stopped arrivals. An arrival difference between full and axis-only RP-CCR occurred in the east phase of the shifted-west north layout and in the negative phase of the north offset layout. Within each of those two ablation pairs, only full RP-CCR reached the strict goal. RPP also reached the strict goal in the affected north offset phase. Both RP-CCR configurations had the same arrival status in the ten other pairs. These observations describe the registered phases and layouts. Ranking on unseen environments remains open.


![Strict arrivals, safety refusals and bounded nonarrivals by method and registered phase](figures/dynamic_matched_phase_dispositions.svg)

**Figure 21.** Each row shows the outcomes of the five methods in one registered phase. The two rows per layout share the same geometry. Across the 60 assignments, 11 were strict arrivals, 37 were safety refusals and 12 were bounded nonarrivals. Zero assignments were technically censored or unexecuted in this reconciled readout. [Method totals and source ledgers](DYNAMIC_METHOD_DISPOSITIONS_20261207.md)

Across the twelve matched phases, the full and axis-only RP-CCR variants recorded 114 and 116 proposal calls, respectively. The per-phase full variant count was higher in three phases, lower in two and equal in seven. The two arrival gains occurred with 8 versus 6 calls and 6 versus 11 calls. These counts describe realized calls within the registered ceilings. Per-call computational cost and elapsed time remain open. [Proposal counts, movement steps and measured clearance](DYNAMIC_PROPOSAL_WORKLOAD_20261207.md)

All twelve bounded nonarrivals stopped at a final decision that passed the standalone brake check and produced no motion candidate certificate. Nine arms returned zero commands, two returned reverse commands outside the common forward domain and one returned a nonzero native status without a command. These are outcomes of the evaluated adaptations and domain. Among the 37 safety refusals, eight ended at the standalone brake check and 29 ended after progress-bearing motion failed certification. [Terminal decision records](DYNAMIC_TERMINATION_EVIDENCE_20261207.md)

Of the eight rejected standalone brakes, seven fell below the predicted actor clearance floor. The remaining case was the west-phase DWA run in the shifted-west north layout, where the static clearance bound fell below the floor. Across the other 29 safety refusals, all 221 progress-bearing terminal motion candidates with full braking cleared the static and legality gates and fell below the predicted actor clearance floor. The bounds cover the full motion and brake. [Certificate gate breakdown](DYNAMIC_REFUSAL_GATE_EVIDENCE_20261207.md)

In the positive phase of the staggered north layout, the archived five-step request at the matched 3,290-step root had the same predicted motion clearance in the two RP-CCR variants (0.269369 m). The complete braking segment's actor bound was 0.243744 m with periodic history and 0.242913 m with axis-only forecasting. Only the full variant's brake cleared the original threshold, which locates the admission difference at braking. Across the two separate terminal roots, two of fourteen motion certificates fell below the actor floor during motion, two during braking and ten during both segments. The two recorded safety refusals remain in the original ledger. [Saved-tape segment readout](https://github.com/frank8763/phase-/releases/tag/phase-v2841-staggered-refusal-segments-segments-20261206)

In the negative phase of the same layout, the two RP-CCR variants evaluated the same 160-step request at the matched 3,160-step root. The motion bound was 0.317008 m in both variants. The complete braking bound was 0.245382 m with periodic history and 0.217662 m with axis-only forecasting. The axis-only variant admitted the shorter 80-step request with a 0.271791 m braking bound. Both measured arms reached strict stopped goals. Together with the positive-phase result, these matched decisions locate both observed admission differences at the braking segment on this layout. [Negative-phase segment readout](https://github.com/frank8763/phase-/releases/tag/phase-v2843-staggered-negative-segments-segments-20261206)

Across the two phase pairs with different strict arrival outcomes, the first matched admission differences occurred at the braking segment of the common motion request. The two evaluated admission differences on the staggered layout also occurred during braking, with equal arrival outcomes within each phase pair. These four decisions describe the registered histories and requests. [Matched motion and braking evidence](MATCHED_BRAKING_ATTRIBUTION_20261207.md)

## 7. Discussion

The strongest present result is that RP-CCR can complete a full dynamic recovery chain under its original simulation contract and can reproduce some complete executions exactly. The current common tasks also provide seven successful new-phase examples. The evidence infrastructure allows refusals and technical failures to remain visible rather than treating a successful process or a collision-free prefix as a navigation success.

The comparison has substantial limits. Native baseline behavior is mediated by declared vehicle adapters and a common family of execution requirements, with method-specific query and candidate-prefix schedules. Some methods stop before observing the moving actor, so their failures cannot establish inferior dynamic-obstacle handling. Candidate priors, speed settings and computational budgets differ. The reserved-route ablations identify an admission and completion benefit in the measured histories. The refreshed-root pairs favored different methods on strict arrival. Full RP-CCR alone arrived in the north comparison, while RPP arrived on the east map and RP-CCR missed the heading limit. The task population and phase selection leave broader transfer and algorithm ranking unresolved. Improving a baseline after observing its formal outcome would create a new development version; it cannot replace the old result.

RPP also reached the strict goal in both tested B perturbations when given the shared long-duration candidate bank. The observed mechanism benefit therefore extends to a different proposal generator in those conditions. An algorithm-level comparison needs the same forecast, braking gates, route information and admissible duration bank for each native proposal generator, with independent scenes and actor histories. [Matched RPP duration evidence](../../PHASE_B_COMMITMENT_TWO_PERTURBATIONS_20261206.md)

A source inspection additionally isolates differences between the DWA and RPP systems. Their response-checking files are byte-identical and three causal observation functions have identical syntax trees; this does not prove equivalence of their full runtime dependencies. DWA queries the goal directly using a forward-only admissibility mask, a0.08m/s acceptance cap and a10-native-tick query interval. RPP requires a planned path and gear segments, uses a signed-speed projection with a near-zero deadband and0.1m/s cap, and queries every5ticks. The old results therefore compare disclosed adapted systems, rather than controller modules with matched frontends, action transformations and query schedules. A new matched-module comparison remains unexecuted; no individual difference is identified here as the cause of the recorded refusals. Exact source witnesses are retained in `runs/v2182_fairness_mechanism_diagnosis/REAL_SOURCE_WITNESSES.json`.

For a stronger method paper, the next evidence should connect a precisely defined recovery mechanism to an observed outcome difference under a credible matched comparison. Independent confirmation should then test a frozen final system on tasks not used for development, including new geometries where the proposal generator is applicable. A pure simulation contribution also needs a clear treatment of model error and timing assumptions. Hardware performance remains untested and is not inferred from the simulator.

### 7.1 Target contrasts for the next evaluation

A system comparison and a module comparison answer different questions. A
module contrast must hold the available information, nominal route, frame and
gear mapping, query cadence, response-profile checks and final evidence gates
fixed. Merely using the same response predicate is insufficient. Preliminary
source reads of four selected integrations show identical prove-function ASTs,
but DWA uses a10-native query period with10+2200shadow and5+2200admission,
RPP/MPPI use5-native queries with5+2200admission, and SVG uses5-native queries
with both10+2200shadow and5+2200admission. These selected-version observations
are not an all-assignment source-lineage audit or a cause of any individual
refusal. The original system results remain valid records of their disclosed
integrations; they do not become a matched-module comparison.

The selected PSF/PCBF development sources already contain byte-identical
geometric nominal-controller files, declaring0.08m/s speed and0.6m lookahead.
This selected-source observation does not establish equal realized nominal
inputs or an executed nominal-only control arm. Their navigation scopes differ:
the PSF development attempts a whole route, while the selected PCBF progress
source is a bounded250-cycle component. Those outcomes cannot identify the
isolated contribution of either filter. A future module contrast must retain
the same nominal inputs and external supervisor in the nominal-only arm as
well as the filtered arms; it remains unexecuted.

The SCCR-CP adapter adds a further identifiability constraint. All three saved
inner-controller fixtures request4.2048m/s before the common0.1m/s projection.
At those requests, the adapter's local Jacobian from virtual steering/wheel
speed to body speed/yaw rate has rank1: steering sensitivity remains, but
virtual-wheel perturbations within the same saturated regime cannot change
either projected output. The saved wheel requests are identical, so this is
not an observed suppression of a policy difference or a learned-versus-nominal
effect estimate. A future residual-module contrast must freeze the same nominal
controller and report raw, projected and admitted action separation before
attributing complete outcomes. It must not tune the old mapping to create a
favorable separation. This saved-data diagnosis neither causes nor resolves
the component's predicted-clearance refusal; details and input hashes are in
`docs/SCCR_ADAPTER_SENSITIVITY_V2206_20261128.md`.

For the RP-CCR mechanism contrast, retain every locked phase and compare the
complete and ablated variants within the same task. Record three distinct
events: entry into the target branch, a change in the selected admissible
candidate, and a change in the complete measured outcome. A different choice
alone is not a navigation benefit. Classify activation from common
pre-intervention evidence when defining a stratum; selecting only tasks solved
by the complete method conditions on its outcome and cannot define independent
confirmation. Report inactive, interrupted, refused and unexecuted tasks
alongside any activated stratum. The existing eight newly designed development
assignments have not executed and are not confirmation results.

Their prospective analysis addendum retains all four tasks and the eight
counterbalanced assignments, with two task pairs per mechanism. The primary
descriptive endpoint is qualified whole-task completion, with technical gaps
classified separately and unexecuted slots retained as unexecuted. For time
selection, distinguish zero-wait refusal with positive-wait acceptance from
zero-wait acceptance with a larger-slack wait selected: the original rule
maximizes reserve slack before minimizing wait, and neither selection change
alone proves faster arrival. Activation subsets are descriptive because branch
entry can depend on the intervention. The complete analysis design is retained
under `experiments/v2208_fixed_development_analysis_plan/`; it supplies no new
execution authority, outcomes or independent confirmation evidence.

The no_time contrast retains the registered candidate computations and changes
selection eligibility only. The no_onward contrast removes the pre-execution
continuation check while retaining the original prefix/stop checks and
post-handoff replanning. Its removed computation is part of the intervention;
equal total work cannot be assumed. Observational logging must not add model
queries, and syntax equivalence after removing hooks does not establish equal
wall-clock behavior under a deadline. New source/runtime and complete capture,
replay and independent safety qualification remain prerequisites, rather than
being waived to obtain a favorable pair.

The onward acceptance predicates also differ. The full source checks feedback
on the composed prefix-plus-continuation proposal against the original goal;
the ablation checks the standalone prefix with its endpoint as the local
terminal goal and still requires measured continuation afterward. A composed
admission does not provide the unexecuted standalone-prefix result. Composition
assertions and deadline breaks can terminate evaluation, and the visited
candidate sets need not match. Thus this contrast includes continuation search,
admission interpretation and computational cost; it is not a proven nested
feasibility-set comparison. A two-flag synthetic selector cannot substitute for
these actual predicates. Future evidence must bind candidate rows, origin,
memory and time offset, retain unknown counterfactuals, and connect the observed
divergence to a complete measured outcome. Exact static witnesses are in
`docs/ONWARD_CONTRAST_SEMANTICS_V2207_20261128.md`.

## 8. Conclusion

RP-CCR combines measured-state recovery with predictive motion checks and a retained braking continuation. At the common 2,100-step commitment limit, full RP-CCR reached the strict stopped goal in five of twelve registered dynamic phases. The axis-only variant and RPP each reached three, and DWA and MPPI reached none under their registered adaptations. The forecast ablation had two pairs with an additional arrival for full RP-CCR and ten ties. In the staggered north layout, forecast history changed a matched admission in each phase while the strict arrival classifications remained the same. The separately measured static four-method comparison in that layout yielded one strict arrival, for RP-CCR. The evidence supports local mechanisms and observed completion differences on these simulated layouts. Performance on unseen layouts and under hardware timing remains open.

## Data and implementation availability — internal drafting note

The canonical project is `https://github.com/frank8763/phase-`. Source and selected runtime evidence are retained with version and SHA256 recovery records. The current manuscript, reporting readouts and later software preparations include local additions after commit d6dae and the sealed V2185 runtime archive; inclusion in those earlier artifacts is not claimed. A submission supplement must list the exact final code commit, licenses, runtime recovery indices and restoration instructions rather than linking only the repository landing page.

The current claim boundary is maintained in `CLAIM_EVIDENCE_MATRIX_20261127.md`
beside this draft; its28November update is indexed with exact local byte hashes
in `runs/v2152_weekend_research_program/CLAIM_PROVENANCE_INDEX.json`. The index
distinguishes a saved remote-closure record from local later analysis, design
and failed preparation. It does not perform a new remote verification or a
restoration test and supplies no new runtime authority.

Structural source witnesses also require an identified parser. In a later
source-only preparation, all fifteen original file SHA256 values were unchanged,
but their raw Python AST-dump hashes differed under Python3.10 and matched the
saved witnesses under Python3.12. The preparation stopped without executing
an original class or controller. Consequently an AST hash is interpreted only
with its parser version and serialization schema; it does not replace a byte
hash or establish numerical equivalence across runtimes. Future reproducibility
records must identify both the source parser and actual numerical interpreter.

The historical64-row snapshot and mechanism readout remain under `runs/v2111_paper_parallel_readout/`. Current72-row classifications and input hashes are under `runs/v2130_common_results_readout/`. Canonical development results are separately under V2137(PSF), V2135/V2141(PCBF), and V2144(SCCR depth acquisition). This reporting update adds no model, optimizer, physics, replay or new independent physical audit. Its provenance records exact input SHA256 values; late edits are not claimed to be included in earlier sealed Releases.

The six-layout outcome table was reconstructed from the six independent Release archives and matched the original V2830 readout. The archive verification covers indexed bytes and outcome accounting. Full simulation restoration on an independent host remains open. [Six-layout reconstruction](NORTH_STAGGERED_REFERENCE_REPRODUCIBILITY_20261207.md#reconstructing-the-six-layout-outcome-table-from-archived-bytes) · [North dynamic archive verification and reproduction](NORTH_REPRODUCIBILITY_20261207.md)

## References

1. Fox, D., Burgard, W., Thrun, S. The Dynamic Window Approach to Collision Avoidance. IEEE Robotics & Automation Magazine 4(1), 23–33, 1997. https://doi.org/10.1109/100.580977
2. Rösmann, C., Hoffmann, F., Bertram, T. Integrated online trajectory planning and optimization in distinctive topologies. Robotics and Autonomous Systems 88, 142–153, 2017. https://doi.org/10.1016/j.robot.2016.11.007
3. Macenski, S., Singh, S., Martín, F., Ginés, J. Regulated Pure Pursuit for Robot Path Tracking. Autonomous Robots 47, 685–694, 2023. https://doi.org/10.1007/s10514-023-10097-6
4. Williams, G., Drews, P., Goldfain, B., Rehg, J. M., Theodorou, E. A. Information-Theoretic Model Predictive Control: Theory and Applications to Autonomous Driving. IEEE Transactions on Robotics 34(6), 1603–1622, 2018. https://doi.org/10.1109/TRO.2018.2865891
5. Honda, K., et al. Stein Variational Guided Model Predictive Path Integral Control: Proposal and Experiments with Fast Maneuvering Vehicles. ICRA, 7020–7026, 2024. https://doi.org/10.1109/ICRA57147.2024.10611021
6. Rastgar, F., et al. PRIEST: Projection Guided Sampling-Based Optimization for Autonomous Navigation. IEEE Robotics and Automation Letters 9(3), 2630–2637, 2024. https://doi.org/10.1109/LRA.2024.3357311
7. Wabersich, K. P., Zeilinger, M. N. A predictive safety filter for learning-based control of constrained nonlinear dynamical systems. Automatica 129, 109597, 2021. https://doi.org/10.1016/j.automatica.2021.109597
8. Wabersich, K. P., Zeilinger, M. N. Predictive Control Barrier Functions: Enhanced Safety Mechanisms for Learning-Based Control. IEEE Transactions on Automatic Control 68(5), 2638–2651, 2023. https://doi.org/10.1109/TAC.2022.3175628


### SCCR applicability boundary, V2171 (2026-11-27T19:51:23.518125+08:00)

Complete measured186-input/two-frozen-actor acquisition passed only as a log-only component (V2170). V2171 saved-input source arithmetic validates risk/shield interfaces but finds the historical environment performs post-step direct vehicle position/orientation/velocity corrections, incompatible with the common no-state-injection plant. Native full-environment SCCR is not a valid drop-in comparator. A separately identified controller-only common-plant adaptation remains unqualified; residual-policy output is not body velocity or a final safe actuator command. Three all-clear saved frames and synthetic risk/negative tests are not navigation outcomes. No new formal samples; original120 remains72closed/7whole/48unexecuted. See `docs/SCCR_CONTROL_CONTRACT_V2171_REPORT.md`.


SCCR control-adapter preparation (V2173/V2174): original inner-controller arithmetic, nonzero actuator-unit equations and recovery negatives passed on saved inputs only. Raw virtual requests exceed the shared speed domain. An explicitly labelled common-command projection passed software domain checks; it changes actuation interpretation and is not native environment equivalence or physical qualification. Any future shared-route controller-module comparison must be separated from full-system comparisons and disclose frontend/adapter policy uniformly. No new formal sample or navigation arrival. Details: `docs/SCCR_INNER_CONTROL_V2173_V2174_REPORT.md`.


### SCCR-CP first common-plant component refusal (V2176)

The explicitly identified controller-only/shared-route variant completed full measured sensor acquisition and two frozen actor forward calls at the initial state, but its first10+2200shadow proposal was refused by the unchanged predicted-geometry supervisor: minimum0.24300174789934914m against required0.24353421020226934m (0.0005324623029202m shortfall). Proposed common request wasv0.1m/s,w0.010887211727453862rad/s. No nonzero normal control was applied. The vehicle completed200error-stop steps with200-step exact fullstate/ctrl/mocap replay, zero contact mismatches, minactual0.31498918194116166m; the independent actual-prefix, one complete186-frame and one saved prediction-profile audit passed. This is a component-level predicted-clearance refusal, not observed collision, global infeasibility, native SCCR performance or whole navigation success. No safety threshold reduction or same-input retry follows; switch to the independent PRIEST applicability branch after evidence closure. Original120 is unchanged72closed/7whole/48unexecuted. Modelwork2210Python/0CPP is only the recovered q1159 subset; factory internal/Allocator/fullwork remain unknown. See `docs/SCCR_COMPONENT_V2176_REPORT.md` and canonical component/runtime closure records.

PRIEST representation prerequisite (V2177, geometry only): a separately declared shared exact-vector map with orientation-coupled full rectangle admits the fixed initial pose with clearance0.24500009417533875m against the unchanged0.24353421020226934m floor. Fixed rotated/occupied negatives reject;3312derivative checks maxerror1.71e-9. This changes frontend representation for a proposed equal-input new group, does not modify the old raster buffer/failures, and is not native-author PRIEST optimizer, vehicle or navigation qualification. No new optimizer/model/formal execution.

V2177 preparation additionally identified a necessary timing incompatibility in the captured common-scale PRIEST adapter request: selected endpoint1.003237m exceeds the10s/0.1m/s continuous speed bound1m and acceleration-from-rest bound0.95m. This does not replace old first refusals or imply published-method failure. A separately labelled orientation-state arc projection subsequently completed two fixed SLSQP mathematical cases, with a0.6m ideal endpoint and independent ideal-geometry readout. It is not native-author PRIEST/CEM. Its perturbed-reference output moved laterally only1.233micrometres, so it does not establish substantive turning or vehicle capability. Full physical and comparison gates remain unmet; the source-frozen preparation snapshot is superseded by `docs/ORIENTATION_PROJECTION_V2177_V2178_RESULT.md`.

A later, separate ideal linear diagnostic helps interpret that limited positive.
Using the saved straight speed schedule, fixed endpoints and the exact original
position/heading/curvature objective scales, one equality-constrained quadratic
calculation predicts1.232643micrometres of lateral response to the3.454131mm
reference perturbation. The saved nonlinear result is1.232683micrometres;
maximum lateral discrepancy is4.28e-11m. This fixed local result is consistent
with attenuation by the declared regularization and endpoint constraints,
rather than evidence of an inability of the published PRIEST method to turn.
The diagnostic fixes speed and omits active geometry/acceleration constraints
and nonlinear terms. It neither reruns the closed optimizer nor qualifies a
new navigation method. A substantive turning capability test remains necessary.
