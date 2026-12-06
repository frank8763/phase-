# Recover the unused crossing speed screen after a wall-clock comparison

V2753 stopped on the first equality check before any candidate
prediction. It compared the absolute wall-clock timestamp in
each body-command log. The corresponding speed, yaw request,
measured velocity fields and reverse flag match. Full native
state includes the simulation clock and must still match.
Keep the original technical failure and readback.

Compare the five original physical command fields and retain
every state, time, contact, lidar and root check. Run the three
unused original screens once after V2754 under the original
CPU2 isolation and dual locks. Preserve the 600-second screen
cap and conservative original cutoff of 2026-12-08 16:49:20
Asia/Shanghai. No new native proposals or vehicle steps.
