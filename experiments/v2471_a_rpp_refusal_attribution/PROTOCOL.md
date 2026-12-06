# Forecast age, command curvature and commitment at the RPP refusal

Use only the archived V2470 physical trace at its first common-gate
refusal. Reconstruct the original 40-second actor envelope and
original failed five-step RPP certificate exactly. At the saved
refusal root construct a fresh envelope from measurements already
available there. Compare both envelopes with each of two commitment
durations, five steps and the remainder of the original 3,400-step
normal window. Cross the observed RPP and observed certified-macro
speeds with the observed RPP curvature and zero curvature. Recompute
yaw rate from speed and curvature. This fixes sixteen forecasts,
each with the original 2,200-step brake.

Report the original certificate, forecast coverage, actor and static
bounds, stop and goal predictions. Also report measured eligibility
for the stop-root long-action rule. Actor truth is only used in
offline coverage checks. No new vehicle integration, tuning,
formal assignment or historical overwrite. The only analytic
physical diagnostic is one CPU2 process under its normal isolation
and locks, capped at 300 seconds. CPU5 verifies actual Git and
independent Release readback and precise cleanup. Up to 20 minutes.
