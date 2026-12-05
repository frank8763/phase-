# Fixed-duration physical ablation on the held-out B crossing

Perform one new development arm at the V2407 −0.30 m/+4 s crossing, seed
10060104. Use the V2407 initial full state, observation policy, scanner,
actuators, short steps and dense causal forecast. Change only the long
commitment rule to the V2399 fixed 2,100 forward steps with safety-only
admission and the original 2,200-step complete braking. The known target
endpoint for this shorter motion lies outside the goal, and the real whole
outcome stays open. Freeze before any physical work.

Require real source and Release readback, the original reference
preflight, and a rehearsal on the broad-fixed real history that reproduces
all prior commands and the screen's first dense-fixed state/control
prediction and clearances. The certified root from the rehearsal is
never passed to the online driver. During the physical run independently
construct the certificate from live measurements. Preserve full native
state, control, contact and lidar records. Require numerical replay and
both independent audits. Compare exact physical prefixes against the
prior broad-fixed arm through the forecast intervention and the prior
dense goal-aware arm through the first tail-control difference.

Retain the V2407 results. Do not rerun +0.30 m/−4 s, since both dense
rules selected the same commitment at the same measured root there in
V2434. Broad goal-aware remained certificate-only in that screen.
One physical attempt, at most 720 seconds, after a 120-second zero-plant
preflight, and one 90-second saved-trajectory comparison. At most 1,500
seconds total, including Git and separate Release byte readback. CPU2
original Phase dual-lock and sandbox, CPU5 dispatch and transport.
Retain the raw run and input anchors, clean exact verified transport
copies. No formal tasks, Stage, training, robot or submission.
