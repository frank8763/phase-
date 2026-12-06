# First measured forward block on the third east leg

Recreate the original V2694 10,320-step prefix. Require exact agreement
in every state and actuator trace array, simulation time, causal lidar,
contacts, decisions and command values. The separate wall-clock log
column is retained outside command equivalence. Require measured rest
and the original rear-to-forward cusp pose before the direction change.

Use the V2695 selected 2,600-step forward prefix and complete 2,200-step
brake. From the freshly measured root recheck the stand-alone brake,
command sign, full certificate and actuator legality. Keep the original
prediction floor, 0.15 m physical floor, contact, self, root-state and
exact replay criteria. Stop after the block or on refusal. Record third
leg progress and the stopped pose. This is one bounded development
continuation, with no other physical slot, new solve, or formal score.

CPU2 capture, replay and independent audit use the original isolation
and dual locks for at most 2,400 s. CPU5 dispatch and actual Git and
independent Release readback are bounded to 4,200 s.
