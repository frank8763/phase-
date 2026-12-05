# Vertical routes with a fixed tracking reserve

The V2408 full reference traces expose spans where even the full fallback
cannot certify a five-step move plus the original full brake. Try one route
generation change: raise the route design floor from 0.26 m to 0.30 m for
both directions. The extra clearance is a planning reserve for measured
tracking loss. Preserve the lattice, steering domain, terminal tolerances,
scene, seed and independent continuous footprint measurement. Keep both
outcomes, including initial infeasibility and bounded search failures.

One CPU4 geometry run capped at 150 seconds, with no simulation. Do not adjust
the floor after seeing the search. Verify the old source and the new result
through Git and independent Release before a new source or drive may use the
route. All original physical and predictive vehicle safety gates stay intact.
Stage, hardware, training and formal additions remain outside the wave.
