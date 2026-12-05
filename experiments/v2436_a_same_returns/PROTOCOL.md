# Same clean lidar returns with alternative A actor trajectories

Use both V2426 audited measured prefixes through native 3,750 and the
same V2427 3,400-step predicted action with complete 2,200-step stop.
Rebuild and verify its original state and control hashes. Determine
whether a declared periodic alternative can preserve every clean
first-return bin and come closer to the predicted vehicle.

This is an evaluator-only witness search. Fix actor x and radius to
their evaluator values. Constrain the full y sweep to the archived actor's
sweep, with frequency in [0.055, 0.075] rad/s, speed at most 0.08 m/s
and acceleration at most 0.005 m/s². Test nine uniformly spaced frequencies.
Fit the three anchor values at native 0, 1,875 and 3,750 from the
archived actor only to seed the search. At each frequency test the 26
nonzero directions in the three anchor values with increments in
{-1,0,1}. Along each direction intersect the same-bin intervals at
every recorded frame. Evaluate four interior quantiles per feasible
direction, retain the twelve lowest-clearance contractual alternatives
per arm and exactly verify every clean bin for each witness. Keep the
original actor as a separately verified reference, never as a witness.

Report the best verified witness, if available, and whether its
evaluator clearance crosses the original forecast margin. This finite
search may miss other alternatives. No clean measurement, actor truth
or candidate parameter is given to any online policy. No new
admission, vehicle moment, physical assignment, or formal assignment.
CPU2 dual locks and Phase isolation for prediction and calculation,
one screening run at most 300 seconds. CPU5 verifies sources, uploads
and verifies Git and a separate Release, then cleans exact verified
transport copies. At most 900 seconds from dispatcher start including
waiting for the previous B scope. No Stage, hardware or training.
