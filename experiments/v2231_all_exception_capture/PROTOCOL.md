# Driver-bound all-exception capture implementation (DRAFT, not admitted)

Implement the actual missing lifecycle identified by V2229: observe the complete
original step call, not only exceptions in Vehicle.check or existence of an old
FAILED_NATIVE_STATE.npz. Preserve before, immediate native-return and final
fullstate, all appended contact classifications, original exception chain,
original counts and known-returned versus inflight-unknown status.

Normal successful steps keep only counters and one transient observation;
do not revive the closed V2220 full-per-attempt JSON sink or V2183 codecs/layouts.
All successful-step original rows, original capture,2200stop/200errorstop/Nplus1,
causal/source/contact and replay/audit gates must remain intact. Supplemental
failure states never fabricate a missing original row or a clearance value.

This draft observer requires a genuinely pre-reserved complete writer before
attachment. Its callback is an interface, not proof that that writer exists.
No production writer, driver integration, Source/native qualification, model,
physical step, replay or auditor is authorized by this draft. Unknown native
completion or observer/writer failure permanently blocks further actuator calls.
A fully captured normal exception permits only the original single error-stop
sequence of at most200 calls; a second exception blocks all further calls.

Next: bind real quota-reserved original-schema NPZ/contact/exception emission,
then bounded implementation tests under a fresh S2152 precharge. Source SHA and
all-in future capacity, original replay/auditor and actual remote recovery must
be qualified before ANY original vehicle owner. Never use synthetic callback
receipts as physical admission. Keep48formal tasks unexecuted until actual runs.
Current source preparation is LOCAL after V2230 and has not been imported or
tested; include its exact bytes in the future independent reporting Release.

## Implementation test scope (before any production qualification)

The new source now implements the pre-held exception-only quota channel and
same-six-field compressed NPZ/fsync/bitwise-readback writer. It is NOT bound
to an admitted driver and those filesystem/encoder operations are not tested
by this scope. One CPU0<=120s unit run exercises the seven source-exposed fault
families, distinct not-called/inflight-unknown, original exception identity,
writer fault,200errorstop limit and bounded successful transient retention.
It also imports only the unchanged stdlib WriteProxy and routes actual bytes
to BytesIO with an explicitly synthetic quota object. Test normal-grant expiry,
protected-byte debits/path reuse and oversize refusal. No mock receipt or quota
is a production reservation, fairness proof, new capacity or physical admission.
Report all unit outcomes and all untested production paths separately.
