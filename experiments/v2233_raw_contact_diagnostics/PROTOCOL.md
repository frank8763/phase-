# Raw contact diagnostics and sticky exception stop

Implement evidence missing from V2231: before/immediate/final contact buffers,
exact geom IDs, distance/position IEEE754 bits, catalog/source reference and
explicit cache-stage provenance. No engine collision/kinematics call, model,
actor, policy, predictor, allocator, original step or replay/audit is run here.
This supplemental exceptional metadata does not replace normal contact traces
or original six-field NPZ, and does not reopen V2183 codec/layout experiments.

Any exception from an original vehicle step permanently blocks further native
calls, regardless of writer receipt. Navigator/solver refusals outside step
still leave the original200errorstop sequence intact; its bound is unchanged.
This follows the first physical/source/evidence anomaly stop rule. Preserve
original exception identity and known-returned versus unknown even if the
canonical count was not incremented. Do not invent a missing row or contact.

Raw cached contacts are NOT automatically final-state collision evidence.
Report whether a new ORIGINAL check-appended contact frame matches their IDs
and distance bits. Missing, partial and known-empty buffers are distinct.
Capture errors remain diagnostic and blocking. Callback complete=true never
permits another native call after a step exception.

Use reversible typed JSON for supplemental failure metadata floats/containers,
so nonfinite contact distances and negative zero survive without lossy JSON.
Normal original trace/schema and NPZ encoder are unchanged. Complete live driver,
capacity/contact cardinality, Source dependencies and independent replay-auditor
are still unqualified. No physical admission from any unit/saved-record result.

One CPU0<=120s implementation test: synthetic buffer fault matrix and exact
typed-metadata roundtrip, plus read-only existing S2176/S2180 CONTACTS.json.gz
counts/bit-roundtrip. Saved four-tuple traces lack contact positions: NEVER
fill positions or call them live complete raw buffers. Report both cohorts
separately; eight observed support contacts disprove a hard4contact bound but
do not prove a future8contact bound. No old source/qual/replay/audit rerun.
Precharge64KiB S2152/joint<2MiB; one new selected Git/Release actual SHA closure.
All inputs/anchors retained; new credit0.120/20/new8 and48unexecuted unchanged.
