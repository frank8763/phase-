# Continuous shared depth producer implementation

Source inspection found a concrete blocker in V2223: its CommonUnionProducer
accepts every5native up to12001frames but loads the frozen V2176 depth sampler,
whose actual capture asserts k in [0,5,10]. Thus it cannot produce a fourth
live186 observation at15. This is a source contradiction, not a new observed
physical failure. Preserve old closed sources and results.

New implementation copies the original depth sampler and observation producer,
changes only the registered capture cadence to an explicit finite contiguous
0,5,... endpoint and binds the producer to this new sampler with its actual
source SHA. Transactional cadence poisons on capture/save failure; no silent
skips, retry, frame replacement, or successful counters after a failed frame.
Original camera alias, render/extractor calls, rawframe save, original24feature
check, state immutability check and equal availability to ten methods remain.
Original renderer/extractor/actor/model are NEVER imported or executed here.
New full producer has unconditional denial before every import until qualified.

One CPU0 stdlib control test <=120s: complete12001tick cadence plus finite
out-of-order/duplicate/failed-frame/nested/outside-endpoint negatives. SourceAST
erasure must recover original sampler and producer except declared cadence,
source-path and constructor-argument changes. This is implementation evidence,
not physical or renderer qualification. Future raw64x64frame storage for all
12001frames is not assumed affordable; full capacity must be separately proven
for the actual assigned scope before Source. No old window is extended.

Precharge64KiB existingS2152/joint<2MiB; new one Git push/ref and Release with
actual everyblock/member/whole/index SHA. RAMtransport, allinputs/anchors kept,
no new credit.0Source/model/render/NN/physics/replay/scientific audit/formal;
48unexecuted and120/20/new8 unchanged. Do not launch from control-test PASS.
