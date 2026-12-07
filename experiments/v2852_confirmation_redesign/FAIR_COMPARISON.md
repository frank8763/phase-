# V2852 paired comparison contract

## Common episode

- Each task binds the map, reference digest, body-center start and goal,
  heading, sensor seed, actor-on flag, simulated clock and evaluation
  thresholds. Reset the same stopped integration state, control memory and
  method state for every arm. The method-visible clock starts at tick zero
  and advances by 0.01 s per native step. The dynamic phases are defined at
  tick zero. Use a fixed 2,200-tick stationary prefix from reset for all
  conditions. G2 must qualify its real state and safe stop authority before
  entry. Neither observed traffic nor results can choose a prefix length.
- Public input consists of the same static map and route, goal and plant
  limits, measured body pose and velocity, and causal 32-ray packets at
  ticks 0, 5, 10, ... with 3 m range. All methods may read the same packet
  history through the decision tick. Preserve the Phase lidar profile
  (0.02 m noise standard deviation, 0.06 m clip, 5% dropout). Bind the
  frozen corruptor and reset the call offset to zero for the new task
  adapter. Key the noise and dropout vector by (layout sensor seed,
  native_tick // 5, lidar, shape). Keyed vectors are independent of solver
  calls, waits in wall time and scheduling. Pair inputs are byte-identical
  at matched states and ticks. Different poses produce different rays.
- The simulation/evaluation namespace owns the actor phase, anchor,
  position, realized hits, raw uncorrupted rays and future. The proposal
  namespace receives current and past public values only. A common actor
  class prior admits one axis crossing at speed up to 0.0715 m/s with
  radius 0.10 m. If using a fixed support strip and the frequency prior
  from V2719, derive the strip from the stratum's public ranges for all
  layouts in it and disclose that prior to every method. Bind its world
  axes, extent, speed and timing assumptions in G1. In particular, a
  layout's truth coordinates and its phase seed must stay out of solver
  paths, costmaps, and sentinels. The static condition has actor off.
- Match actual time steps, start states and all packet bytes of the
  stationary prefix across methods of the same task. Independently
  reconstruct that prefix, clock and noise after each arm. Bind one
  public-map-only route representation and cursor rule across methods.
  Convert rear-axle path to body-center goals exactly once where required.
  Match known obstacle occupancy and body frame across frontends. Each
  method keeps its declared costmap, waypoint, proposal and optimizer
  implementation. Publish adaptations and native success separately.

## Decisions and safety

| Quantity | Common contract |
|---|---|
| Plant | Frozen Phase model, action conversion, slew, limits, root state and timestep |
| Decisions | At most 24 including wait decisions |
| Native replies | At most 12 per decision; one work-limited profile for either RP-CCR variant, one RPP/DWA reply when deterministic, at most 12 registered seeded MPPI attempts |
| Forward body requests | 0.005 to 0.10 m/s, absolute yaw rate at most speed divided by 1.32 m; retain the historical numerical domain tolerance |
| Motion durations | Descending 2,100, 1,600, 800, 400, 160, 80, 5 ticks; test at most 84 candidate certificates per decision |
| Episode limits | 24,000 motion ticks. At most four 500-tick shared causal waits before first motion in dynamics, none in static |
| Predicted safety | 0.24353421020226934 m on every motion-plus-brake and independent brake certificate |
| Measured safety | 0.15 m at every step, plus the original contact, self, control and root gates |
| Terminal | Full 2,200-tick brake and exact full-state and control replay; independent physical and causal audit |
| Time | 60 s monotonic decision hard budget including proposal and certificate work; 2,400 s CPU2 hard cap per arm including capture, terminal brake, replay and independent audit |

Reserve complete terminal braking before any motion. Zero is available only
as a shared certified wait/brake. Record reverse, zero, no reply and
out-of-domain proposals with the native return status. Do not silently map
reversing to forward. Keep the ordered duration rules, common progress
criterion of 0.005 m and terminal predicate fixed before holdout. At resource
exhaustion finish the certified stop when authority is retained. A timeout or
missing complete audit receives a technical censor. None converts into a
strict arrival. The hard cap and external supervisor preserve partial records
on failures.

For the four primary methods, the candidate and braking certificates share
the same full causal safety filter, including the periodic-history, axis-cell
and public-support fallbacks in that order. The axis ablation changes only the
forecast source by omitting periodic history. Both RP-CCR variants use the
same proposer bytes and parameters, 60 s cap, decision count, action profile
limit, duration bank and fallback. In a mechanism comparison of two decisions,
require exact matches on the state, observed history, and requested command
before attributing a difference to the forecast and its braking certificate.

Strict arrival requires the final body-center distance at most 0.45 m,
wrapped heading error at most 0.15 rad, translational speed at most 0.03 m/s
and all retained stop and audit checks. Keep the established stopped-state
acceptance checks where stronger. Implement labels from the actual terminal
cause and completed audits. An ordinary refusal for insufficient safety
authority is valid, with its completed audit and exact execution or zero-motion
witness. Exceeding an agreed outcome horizon or receiving no forward reply
with clean audits gives bounded nonarrival. Runtime, safety invariant,
capture, replay or provenance violations require a technical censor and halt
the block. Keep every unstarted row. Preserve the source labels and report
zero-motion common-start refusals explicitly.

## Qualification and reporting

1. G1 resolves the source closure for every path, config, native command
   bridge, parameter preset, transitive import, loaded ELF and model asset.
   Inventory the actual consumption path, plus changed world geometry and
   frame conversions. Commit and read it back from the actual Phase branch.
   Bind the four previously developed native configurations before the
   V2852 method evaluations. Record compile flags, versions, parameters
   and RNG streams. The new layouts and method bytes are frozen separately.
2. When the user resumes vehicle work, G2 runs at most 18 bounded capability
   probes on public fixtures. Use two predeclared static fixtures (straight
   and curved) for the four methods, and one shared dynamic fixture in each
   world orientation for the five dynamic arms. Each fixture exercises a
   known feasible forward command, input clock/pose/costmap agreement,
   thread and work guards, stop retention, complete replay and two audits.
   Include saved-input leakage, clock and out-of-domain negative checks.
   Ordinary obstacle navigation failure on a development map is allowed.
   A baseline that cannot produce a valid forward command on its open
   capability fixture, or that fails an interface audit, blocks confirmation.
   Bound qualification to 2,400 s per probe and 12 CPU2 hours total.
3. G3 runs the eight fixed development layout blocks with the locked methods.
   Report all development results, use elapsed times to revise the forecast,
   and verify the complete analysis pipeline on synthetic ledgers. G1/G2/G3
   require an identical contract for tested and held-out arms. V2852 budgets
   zero parameter searches on its development and holdout sets. A necessary
   model, interface or configuration revision after method evaluations
   requires a separate preregistered wave with all original slots retained.
4. Publish per arm all reply counts, decision counts, candidate counts,
   model/replay steps, CPU/wall times, limits reached and every terminal
   category. Report native DWA samples, MPPI samples/iterations and RP-CCR
   profile search work in their own units. Shared opportunity and time
   ceilings do not imply equal computations or real-time operation. The
   comparison estimates these implementations under the common supervised
   contract and declared generated layouts.
