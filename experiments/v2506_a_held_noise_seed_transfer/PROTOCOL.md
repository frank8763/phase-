# Hold the A1 policy fixed and test a new lidar seed

Use the original A1 +1.00 s periodic actor and geometry, with
the first previously unused integer seed after 10060107,
namely 10060108. Register it without looking at its first
packet. Retain the original stationary and early-observation
arms, original 2,750-step gate and first permitted checkpoint
at 3,750 or 4,000 for the same 3,400-step long action. Require
the unchanged complete 2,200-step brake, original physical
and forecast thresholds, and all independent physical,
causal and numerical replay checks.

Take only one native-zero reference measurement, check full
state and compiled model, and verify real remote readback.
If a registered arm fails its entry eligibility, mark it
unexecuted. Admit each eligible arm once, CPU2 serial under
both locks and sandbox isolation, at most 720 seconds for
each physical experiment including replays and audits.
CPU5 actual Git and independent Release byte readback
and exact temporary cleanup, total service cap 2,700
seconds. Retain the older results and anchors. Report the
noise-seed transfer within this environment, preserving
the independent original observations and scopes. No new
formal assignments, Stage, training or hardware.
