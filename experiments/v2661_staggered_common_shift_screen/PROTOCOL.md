# Common forward re-entry at four measured stopped states

Use the archived V2659 RPP, signed-sampler DWA and budgeted MPPI final
reverse stops and V2658 RP-CCR's first post-reverse stop. Check both the
old public cusp pose criterion and one common physical transition rule.
Require complete recorded 2,200-step braking, measured standstill and
settled rear commands, then a fresh forward motion and complete brake
certificate from that measured state. Do not require proximity to an
algorithm-specific waypoint as a safety predicate. Preserve the original
physical floor, static prediction reserve, steering domain and final goal
pose and speed rules.

First evaluate the same fixed straight 0.04 m/s diagnostic command at
each stop. Then evaluate the benchmark method's own forward request.
RP-CCR supplies the first forward request from its already frozen native
plan, bounded by its original first constant command length. RPP and
signed DWA receive the registered forward leg. MPPI receives the same
remaining mission route and can try up to twelve fresh calls, retaining
the first certified forward candidate. Check 320, 160, 80, 40, 20 and 5
steps and full stop, and require at least 0.01 m of signed displacement
and at least 0.005 m reduction in distance to mission goal. The old
cusp condition remains in the record for counterfactual comparison.

This diagnostic compares transition eligibility at each method's own
archived stopped endpoint. It creates no paired end-to-end or formal result
and executes no physical steps. CPU2 isolated dual-locked analysis up to
400 seconds. CPU5 freezes and verifies Git and an independent Release
within 1,800 seconds.
