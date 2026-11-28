# SCCR-CP projection removes one local command dimension on the saved requests

The three saved V2173 virtual wheel requests are all35.040000915527344rad/s.
At the declared0.12m radius, each requests4.204800109863281m/s before the V2174
common-command projection. The0.1m/s cap is reached at0.8333333333333334rad/s;
the saved request is42.0480011times this boundary. All three requests are
strictly speed-saturated, curvature-unsaturated and outside the deadband.
Independent arithmetic reproduces all three saved projection records exactly
in the reported velocity/curvature/request comparisons (maximum error0).

For fixed steering and positive virtual wheel speed above that boundary, the
declared adapter produces the same(v,omega). At each saved request, its local
Jacobian, with columns(virtual steer,virtual wheel speed) and rows(v,omega), is

```
J = [[0, 0], [0.1 / (0.6 * cos(steer)^2), 0]]
```

This matrix has rank1. Steering sensitivity is retained: at tick0 its nonzero
entry is0.16737785494s^-1 per radian. The curvature-clipping steer boundary is
0.42662749313rad, above the saved approximately0.065rad steer. Thus conditional
local virtual-wheel modulation has no effect on either projected output in
this regime, while steering changes can still alter yaw rate.

This is an adapter Jacobian, not the policy Jacobian. The three saved wheel
requests are identical: these data do not demonstrate that an actual policy
variation was suppressed, nor measure what a nominal-only policy would have
requested. A learned longitudinal contribution cannot be inferred from them.
Unsaturated requests, speed-sign changes, steering, shielding, recovery and
controller history can still affect a future complete trajectory. Derivatives
at clipping/deadband boundaries are not claimed. The projection also differs
from the historical motor differential gain and post-step state corrections.

The implication for a future fair module contrast is specific. Freeze one
nominal controller, shared route/information/mapping/cadence and supervisor;
define the learned residual as the only treatment. Report the raw request,
projection regime, projected proposal difference, admitted command difference
and complete outcome separately. If treatment changes a raw request but both
arms project to the same proposal, record that absence of action separation;
do not call it evidence that the learned policy has no general value. Do not
rescale or tune the old request after seeing this diagnosis to manufacture a
positive contrast. Any new design needs its own frozen tasks and complete
source/capture/replay/independent physical qualification.

This finding does not explain the V2176 predicted-clearance refusal. That
component retains its0.5324623mm shortfall, zero nonzero normal controls and
200error-stop/200exact-replay record. Native full SCCR, SCCR-CP as an adapted
system and a future residual-module contrast remain distinct identities.
Original120 remains72closed/7whole/53valid/12technical/48unexecuted; mechanism20
closed8whole has no established benefit; new8 remain unexecuted/unadmitted.

V2206 used one bounded CPU0/nice19 stdlib saved-data calculation, with source
AST/constants and three input SHA checks. It executed no historical helper,
controller, actor, model, Source, plant, replay or physical audit. Its result is
`runs/v2152_weekend_research_program/SCCR_PROJECTION_SENSITIVITY.json`; protocol
and exact diagnostic implementation are under
`experiments/v2206_sccr_projection_sensitivity/`. Metadata was precharged32KiB
in existing S2152 under the joint2MiB cap, with no new root or capacity credit.
All new materials are LOCAL after d6dae/sealed V2185, requiring future exact
Release member hashes; old sources, failures and archives remain untouched.
