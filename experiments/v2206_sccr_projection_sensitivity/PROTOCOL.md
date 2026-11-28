# Saved SCCR-CP adapter sensitivity, independent mathematical diagnosis

One CPU0/nice19/thread1/GPUhidden stdlib-only arithmetic attempt, <=120s.
Read the complete three saved V2173 inner-output records, V2174 projection
records and source AST/constants. Pin exact input hashes before arithmetic.
Do not import/execute the old projection helper, controller, actor, model,
geometry, Source, Predictor, Allocator, plant, replay or physical audit.

Independently derive v=clip(radius*wheel,+/-SPEED), k=clip(tan(steer)/base,
+/-CURVATURE), omega=v*k, with the declared speed deadband. Check each saved
projection against these equations, classify its strict interior regime, and
derive the local 2x2 Jacobian with input order (steer,wheel) and output order
(v,omega). In the saved positive-speed-saturated, curvature-unsaturated regime,
J=[[0,0],[SPEED/(base*cos(steer)^2),0]]. Report the open wheel interval and
curvature clipping boundary, distances to boundaries and retained steering
sensitivity. No finite-difference sweep, policy inference or input tuning.
Derivatives at clipping/deadband boundaries are explicitly outside this scope.

This diagnoses the declared adapter conditional on the saved virtual requests;
it is not a policy Jacobian, a learned-vs-nominal ablation, a failure-cause
estimate or physical-capability evidence. No assertion that policies globally
have no longitudinal influence: sign changes, unsaturated requests, steering,
shield/recovery, route and history can still matter. A future module contrast
must freeze the same nominal controller and all non-treatment code, report
raw/projected action separation before outcome interpretation, and retain
unaltered physical gates. Do not rescale old requests to manufacture activation.

Output<=8KiB in existing S2152; precharged32KiB/joint2MiB, no new runroot,
capacity credit, qualification, remote claim or formal assignment. One attempt;
record a first failure without retry. All120/20/new8 ledgers remain unchanged.
New artifacts LOCAL after d6dae/sealed V2185, not in earlier Releases.
