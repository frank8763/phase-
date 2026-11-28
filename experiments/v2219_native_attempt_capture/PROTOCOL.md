# Native-attempt evidence seam, new implementation only

The renewed human instruction prioritizes complete experimental recording.
V2181's fixed hold is closed unqualified: it did not cover failed-step or
future-contact paths. This scope does not change its holds, TTL, codec, inputs,
Source claim or window, and does not launch a replacement physical round.

Implement a missing lifecycle component: observe every call to the original
instance's native function, and retain the full integration state when that
function returns but the surrounding original step raises before appending its
canonical row. Preserve the primary exception and mark partial native calls
unknown. A later zero-tail may not erase an unresolved attempt. Successful
steps retain their original recording unchanged. Missing contact classification
is UNKNOWN, never fabricated from a saved maximum or filtered contact list.

The observer copies arrays; it never calls native/check/scan/adapter itself.
It records the post-step state after original cleanup, plus the immediate
post-native state if the surrounding step fails. Thus actor synchronization
and failed safety checks remain distinguishable. It refuses duplicate install,
reentrancy, multi-native steps, and close/detach while a native return is unknown.
It cannot turn an incomplete original prefix into a passing canonical capture.

One CPU0 nice19/thread1/GPUhidden120s software experiment: source-hash/AST
evidence of original failure ordering plus fixed fake failure injections at
before-native, inside-native, after-native-before-count, after-contact and
after-record, followed by a cleanup step. Verify return/exception identity,
zero extra native calls, retained failed integration and unknown blocking.
All fixtures are synthetic; no old module is imported/executed. Code under
experiments; <=8KiB result under existing S2152,24KiB precharge already written.
No Source/model/NN/render/physics/replay/scientific-audit admission. Original
common120/mechanism20/new8 unchanged; all new bytes remain lateLOCAL.

Next production integration still needs a pre-initialization full state/contact/
failed-step/error-tail byte bound, actual writer/driver IO and independent
physical qualification. This observer does not supply that authority.
