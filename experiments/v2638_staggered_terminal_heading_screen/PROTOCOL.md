# Staggered reference terminal heading diagnosis

Use only the fully archived V2637 static reference. Rebuild the locked V2636
predictor from the recorded zero state. Compare model and trace heading before
and after each full brake, report the signed residual at each gear boundary,
and reconstruct the production allocator through the final native frame.
The positive control is the original model's goal heading. The negative
control is the original physical terminal heading outside 0.15 rad.

From the actual final stopped root, screen twelve constant command arcs at
three fixed signed speeds and four durations in native steps. All turn toward
the goal heading at the original curvature limit and append the full 2,200-step
brake. First verify the complete stationary brake. Rank only proposals passing
the original physical prediction, gear, rate and state constraints. Use the
earliest qualified proposal with modeled terminal heading at most 0.10 rad and
distance at most 0.34 m, preferring the smaller modeled heading error on ties.
Require the original static prediction floor. Record all attempts and the
exact selected body requests. Extra terminal margin is for selection in this
development screen. The original strict arrival criteria remain in effect.

One CPU2 isolated, dual-locked saved-state screen of at most 300 seconds. CPU5
dispatch, prior-terminal wait and remote readback in at most 1,500 seconds.
Zero physical steps and zero formal assignments. A passing proposal supports a
separate physical correction wave. Retain the original physical nonarrival.
