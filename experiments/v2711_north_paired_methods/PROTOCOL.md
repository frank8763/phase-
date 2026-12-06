# North dynamic four-method pairing and RP-CCR causal-history ablation

Reproduce each audited V2710 prefix exactly, including complete initial
state, noisy observations, contacts, controls, mocap and the full stop at
tick 7,665 or 7,675. Compare RP-CCR, RPP, DWA and MPPI within each of the
two phases, without using the offline delays or actor truth for decisions.
All four use the same public grid and route, measured observations,
periodic-history actor envelope with axis-cell and public-strip fallbacks,
native speed domain, admissible block lengths and full brake requirement.
Use the V2671 long-block choices, 24 decisions and 24,000 newly moving ticks
per arm. Each method retains its V2671 native proposal limits, including up
to 12 MPPI calls per decision. Actual solver calls, available work counts and
selected blocks are reported separately from the common movement budget.

Execute a fifth arm for each phase with the same RP-CCR proposer, 300,000
expansions and 60-second internal ceiling per call, common decision, wait and
movement caps, ranges, and motion-and-brake evaluator. The sole treatment is
that the evaluator omits the periodic-history intersection and uses the axis
cells with the same public-strip fallback. Both conditions use a 0.243534 m
predictive gate, 0.15 m physical clearance floor and 2,200-step full stop.
Track actual computational work independently. The intervention measures
the periodic-history contribution within the deployed RP-CCR stack.

When a standstill state has a valid brake but no admitted progression,
allow up to four 500-tick causal holds before terminating or resuming. The
same total hold allowance applies to every configuration. Movement stops
on the first refused continuation once moving, with the retained 2,200-step
brake. A solver or integrity failure is a technical censor. Report strict
arrivals, refusals, bounded nonarrivals, technical censors and unexecuted
assignments separately. Replay all native state, actuator and contact data.
Independently reconstruct used authorities and noise, verify coverage, and
bind the actual matched prefix before considering outcomes.

CPU2 with both original locks and isolation, one arm at a time and at most
2,400 seconds per arm. CPU5 performs dispatch and Git and independent
Release readback within the 30,000-second overall window. This independent
layout comparison remains separate from the old formal denominators.
