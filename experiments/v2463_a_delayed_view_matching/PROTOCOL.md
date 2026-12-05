# Prescreen delayed motion at a common A1 decision pose

Use the archived +1-second, seed 10060106 A1 pair. Both arms used
the same request at 27.5 seconds. Reconstruct its two original
750-step certificates with their complete stops before testing
one 1,000-step delayed request from the original stationary
arm's measured root. The fixed change compensates for the other
arm's earlier 250 observation steps. Compare the predicted poses
at the common 40-second decision time using the registered
0.04 m and 0.035 rad matching tolerances. Use the unchanged
online conservative prediction threshold for safety. Report the
new request even if it refuses or the poses do not match.

This is a new saved-root causal diagnostic. No new physical
steps, no comparison count, no real vehicle and no authority
to execute a failing prediction. The vehicle model, command and
full 2,200-stop contracts are unchanged. One isolated CPU2
diagnostic under both locks, up to 180 seconds, with CPU5
source and independent archive byte readback. Overall 12 minutes.
