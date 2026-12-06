# RPP with the same certified long-duration opportunity

The verified V2491 gate admitted the saved RPP command for
2,100 steps and full braking, while the shorter 1,600 steps
failed the original prediction floor. The tested DWA and
MPPI commands had no admitted long duration. Reuse V2485's
closed RPP feedback record as a comparator.

At the identical measured root of B +0.30 m/−4 s, seed
10060104, make one fresh cold RPP request from the real
causal packet and original route. Apply the same frozen
1,600- and 2,100-step duration bank in ascending order,
through the original actuator, actor, static, arrival pose
and complete 2,200-step stop gates. If no duration is
admissible use the valid common hold and complete stop.
Use no future measurements or saved response for the live
command. Independently rerun one cold RPP request on the
recorded causal root and verify the command, request and
costmap identifiers and full decision evidence. Keep the
0.24353421020226934 m predicted and 0.15 m physical floors.

One new developmental RPP arm after V2493 is verified.
Actual and independent solver, model, complete replay and
audits use isolated CPU2 under both locks. Model arm at most
900 seconds, overall CPU5 schedule and transport in at
most 3,400 seconds. Keep separate Git and Release byte
readbacks, original anchors and exact temporary transport
cleanup. No extra native method or formal assignment, no
Stage, training, hardware or external messages.
