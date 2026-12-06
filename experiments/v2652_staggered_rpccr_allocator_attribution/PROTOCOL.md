# Locate the RP-CCR native-search and admitted-model divergence

Reproduce the exact V2650 C++ returned action sequence from the same
archived 3,410-step stopped root. Run the C++ search edge expansion,
the original Python analytical allocator, and the common production-allocator
predictor from that same measured state and controller memory. Use the
same curvature, full brake, sample period and model coefficients.
Compare state vectors separately from actuator controls, report the
first difference at a fixed 1e-8 tolerance, and give the maximum pose
and actuator discrepancies at each gear boundary. Recompute static
clearance independently for every route under its actual modeled position
and heading. Preserve the search code and the earlier geometric refusal.

This is a diagnostic of an observed certified-model disagreement.
The wave adds zero physical integrations, exact plant replay, or formal
assignments. CPU2 dual-locked isolation with at most 300 seconds.
CPU5 freeze, actual Git and independent Release in at most 1,800 seconds.
