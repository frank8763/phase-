# V2218: renewed work, fixed signed-turn geometry

The human explicitly renewed experiments after questioning V2217's closure
while four methods still had unexecuted formal tasks. V2217 remains an honest
historical closure record; its stop instruction no longer ends the overall
human-directed work. All old once-scopes, safety/resource limits and deadlines
remain unchanged. The phase same-chat continuation was recreated successfully,
ending29November09:00Asia/Shanghai, with new original rounds stopping07:00.

One new CPU4 standard-library geometry experiment ran once for2.818s. It tests
two fixed0.6m ideal arcs from the actual common01 origin, retaining the saved
speed schedule, maximum0.1m/s and maximum piecewise acceleration0.0998231m/s².
Both signs have curvature magnitude1/6m^-1 and terminal heading magnitude0.1rad.
Unlike the previous tiny lateral bump, these prescribed endpoints require a
substantive heading change. No optimizer, native PRIEST or vehicle ran.

| Fixed sign | Sampled minimum clearance | Continuous ideal lower bound | Result |
|---|---:|---:|---|
| -0.1rad |0.200595450m|0.200538536m|Refused|
| +0.1rad |0.245000094m|0.244943181m|Ideal static geometry certified|

The original threshold is0.243534210m. Each sign uses6001samples of the unchanged
full rectangle against all10public rectangles,9circles and arena walls. A body
point's rear-relative radius is bounded bysqrt((0.3+0.44)^2+0.375^2). Subtracting
(1+rmax*abs(curvature))*half_arc_spacing=0.0000569133m bounds the clearance
between samples. Positive-side lower-bound margin is1.408971mm. The negative
side first violates at the sampled arc0.0127m; this is a sampled location,
not an exact continuous crossing time. Both fixed occupied-origin negatives
reject; four analytic oracle cases and the saved initial geometry agree.

This gives a feasible ideal geometry target for a later genuinely new
turning-capability study. Both signs are reported, with no retuning or retry.
It does not demonstrate a published PRIEST optimizer finding this arc, actuator
tracking, continuous original conservative-predictor acceptance, unknown-actor
safety,2200tail/200errorstop, arrival, fairness or mechanism benefit. Arc distance
0.6m is not Euclidean endpoint progress. All common120/mechanism20/new8 counts
are unchanged, and the full physical recording/source/audit gates remain open.

Code, protocol, result, this report and renewal records are lateLOCAL after
V2212. No earlier Git/Release coverage is claimed and no closed archive is
reuploaded. Result: runs/v2152_weekend_research_program/FIXED_SIGNED_TURN_GEOMETRY.json.
