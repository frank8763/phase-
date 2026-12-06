# One delay for both held-out dynamic physical references

Use the V2515 fixed phases and integer seconds 0 through 40. The reference
will use the same departure delay for both phases. On the exact remotely
verified V2514 static reference trace, measure actor clearance at every
native pose, including the 2,200-step stop and the initial stationary hold.
For each delay, subtract the original 2 mm and an actor-speed Lipschitz
allowance for a fixed ±0.5 s actor timing variation at each measured pose.
For the stationary hold, also allow half a native sample spacing.
Choose the delay maximizing the worse of the two registered bounds, with
an earlier-delay tie-break. Require each condition to exceed the original
0.24353421020226934 m prediction floor. Preserve the full grid, all
conditions, and old observer startup failures.

This is an offline sensitivity bound on the archived measured poses.
It cannot certify changed physical trajectories between saved poses.
Any later dynamic reference still requires actual full-state matching,
physical and predicted stopping evidence, replay and independent audit.
Use no actor truth in downstream candidate controllers. V2515's separate
oracle waits remain archived. No new formal assignments, no actual
integration. One CPU4 geometry child up to 120 seconds. CPU5 freezes,
archives and reads back within 900 seconds, waiting for the V2524
transport to close first. Retain every prior anchor.
