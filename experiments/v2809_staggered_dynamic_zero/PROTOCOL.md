# Measure both new staggered north dynamic resets

Verify the fixed V2808 two-phase geometry and V2806 static source and
use their original map, route, fixed actor and same lidar seed. Run
both phases in their original positive-then-negative order. Preserve
the public strip half-width of 0.32 m and the V2731 source, frame,
geometry model, full measured state and noisy t0 sensor reconstruction.
The independent witness delays remain in evaluator records.

Each phase checks measured t0 clearance and the original public-strip
2,200-step brake prediction. Keep the 0.15 m physical floor and
0.24353421020226934 m predictive floor, original actor radius, velocity,
footprint, contact, self and actuator gates. Record each admission,
safety refusal, technical censor and unexecuted outcome. A technical
failure leaves later slots unexecuted. A passed zero-state result is a
prerequisite for a separate measured stationary reference. No wait,
vehicle movement, physical replay, native proposal or formal assignment
is executed here.

Run each slot isolated on CPU2 with both original locks and a 180-second
cap. CPU5 binds and independently reads Git and Release under a
1,200-second outer cap. Retain all source and geometry records.
