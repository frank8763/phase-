# RPP command-domain refusals are late gear-gate events in the saved clean cases

The nine clean RPP refusals classified as COMMON_COMMAND_DOMAIN in V2182 all
retain the more specific first-error label `RPP_RAW_COMMAND_GEAR_REFUSED`.
Their canonical independent-prefix records each report3620normal native steps
and3820actual/3820own-replay steps. These are late events after substantial
executed prefixes, not nine initial zero-motion refusals. This does not change
their non-arrival status or qualify a new component.

V2214 reads all twelve fixed canonical RPP records and preserves the original
nine valid/three technical classifications. Every canonical file SHA matches
V2182. Selected navigation and segment-predicate source bytes are inspected by
AST only. No original source is imported or executed; no reply is reconstructed,
no array or geometry is evaluated and no physical audit or controller is rerun.
Exact inputs and rows are in
`runs/v2152_weekend_research_program/RPP_GEAR_REFUSAL_READOUT.json`.

| Task | Original class | Saved audited normal native | Actual/own replay | First actor detection native | Detection timing in available canonical fields |
|---|---|---:|---:|---:|---|
|01|technical|815|1015/1015|none|not recorded in actual prefix|
|02|technical|unknown|3820/3820|none|not recorded in actual prefix|
|03|valid refusal|3620|3820/3820|none|not recorded in actual prefix|
|04|valid refusal|3620|3820/3820|none|not recorded in actual prefix|
|05|valid refusal|3620|3820/3820|3060|during normal execution|
|06|valid refusal|3620|3820/3820|3750|after normal execution, during closure|
|07|valid refusal|3620|3820/3820|2420|during normal execution|
|08|technical|2675|2875/2875|2420|during normal execution|
|09|valid refusal|3620|3820/3820|unknown|physical fields absent from selected canonical completion|
|10|valid refusal|3620|3820/3820|unknown|physical fields absent from selected canonical completion|
|11|valid refusal|3620|3820/3820|unknown|physical fields absent from selected canonical completion|
|12|valid refusal|3620|3820/3820|unknown|physical fields absent from selected canonical completion|

Task02 remains technical despite sharing the gear-refusal label. Its normal
count is not filled from subtraction because that independent-audit scalar is
absent from the selected record. Task08 is also technical. Unknown fields in
later COMPLETION records do not imply that no actor was ever observed. No
additional archived records are fetched to replace them in this readout.

The selected original navigation source checks finite speed/yaw and speed/
curvature bounds before its gear assertion. The selected shared predicate is

```
abs(v) < 0.005 or v * gear > 0.0
```

Under that recorded predicate, a gear rejection implies abs(v)>=0.005 and
velocity opposite to the selected gear. It is not the zero-speed deadband
case. The preceding speed/curvature assertion would already have returned
before this assertion was reached in that source. This is conditional source
semantics, not a recovered numeric refused twist, actual gear value, or a new
proof of every assignment's runtime alias/dependency identity. The assertion
name RAW does not establish unmodified upstream output: the old ExecutableRPP
adapter/projection remains part of the evaluated system identity.

The failure-stage census therefore benefits from a finer description: clean
RPP records reach a late interface gear boundary; they are not automatically
evidence of finite-value, magnitude or curvature failure. Whether the route
segment, tracking/pruning, gear interpretation or another integration detail
caused that boundary is not identified without the actual matched inputs and
reply. No sign flip, clipping, gear-gate removal or cusp repair is validated.

Actor timing also matters. Among the nine clean cases, two have saved actor
detection during normal execution, one first detects during error closure,
two record none and four have unavailable physical fields in the selected
canonical record. A detection during closure cannot establish reactive driving
after discovery. Detection during normal execution likewise does not establish
avoidance competence or a whole arrival. These distinctions prevent a blanket
claim that all RPP failures occurred before sensing the moving actor.

The future capability design should separate sustained straight motion from
persistent route/gear-handoff applicability. A500normal-native forward positive
does not cover a boundary observed after3620normal steps. A later handoff
component would need its own fixed positive/negative design, original complete
stopping/error closure and qualified source/recording lifecycle; this is not
an extension of the old window or permission to execute one now. The DWA/RPP
V2184single-query mathematical positives also do not settle that question.

All original120/20/new8 counts and safety thresholds remain unchanged. This
appendix and its V2214code/result/checkpoint are later LOCAL after the closed
V2212selected reporting Release. Its198member bytes are preserved and are not
rearchived, reuploaded or resealed for this addition. No mechanism benefit,
published-algorithm failure or new runtime qualification is claimed.
