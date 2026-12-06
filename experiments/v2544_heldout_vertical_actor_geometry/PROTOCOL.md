# Independent vertical-route moving-obstacle geometry

Freeze the actual V2519 vertical-offset-corridor reference with the
changed map, physical trace, and full 2,200-step stop. This layout
has not been run with a moving actor. One horizontal actor motion
is fixed at center x=-1.60, y=1.15 m, axis +x, amplitude 1.10 m,
angular rate 0.065 rad/s and radius 0.10 m. Hold two opposite actor
phases, pi/2 and 3pi/2, with distinct predetermined sensor seeds
10060205 and 10060206. Keep each regardless of admissibility.
The actor may cross the route outside the protected junction; screen
the full continuous sweep against unchanged static and junction
margins. No search over actor placements or phase substitution.

Independently re-evaluate actor clearance on the exact saved physical
reference states at integer shifts 0 through 40 seconds, including
initial hold and all 2,200 brake samples. Add the original 2 mm
certificate guard and support +/-0.5 s actor clock uncertainty using
the known speed Lipschitz bound, plus half a native sample on the
stationary hold. Pick the earliest common qualifying delay or record
both conditions as not jointly qualified. Physical and forecast
thresholds are 0.15 and 0.24353421020226934 m. Future candidates must
receive only causal ranges, current measured state and common public
geometry. This screen evaluates the held-out geometry; no vehicle
integration, no navigation result or change to formal denominators.
Bound CPU4 geometry to 120 s and CPU5 preparation/readback/cleanup to
1,900 seconds, after the active Phase wave closes.
