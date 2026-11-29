# Manual four-lane startup repair

The human explicitly approved new bounded lossless console blocking for the
new four-algorithm entry. This overrides the earlier no-new-layout constraint
only for these console logs. Existing physical state/control/sensor/contact
formats, 224 MiB tasks, serial 272 MiB transport, root 512 MiB, all scientific
thresholds and old closed rounds remain unchanged. CPU0/1/2/3 belong to
PSF/PCBF/SCCR/PRIEST and the global cap is 16 GiB. No automation is recreated.

Preparation reserves 24 KiB after the prior conservative 4,169,728 bytes,
within the unchanged 4 MiB preparation ceiling. No S2152 file is added.

`console.py` replaces fragmentation-dependent per-read files with one bounded
binary journal. Every byte, stdout/stderr identity, original read boundary
and order is reconstructible. Fixed 64 KiB data blocks use two flag bits per
byte. At the old 32 MiB observed-stream ceiling the file is at most
41,945,096 bytes, independent of fragmentation and compression. Original quota
open/write charges and separately reserved terminal metadata still apply.
Read size must be limited BEFORE os.read. Unread peer output is explicitly
unknown on truncation or forced termination; EOF is required for completeness.
No normal physical record codec is replaced. A failed/short write poisons the
journal and must never be called a complete record.

`entry_support.py` supplies the actual shared flock descriptions via SCM_RIGHTS over
an inherited stdin socket into each isolated worker. The group retains both
original locks, and each worker holds duplicates of those same descriptions.
Foreign lock identities/CPU/method, duplicate lane, truncated messages and
early group release are refused. Actual source/capacity validation, new once
claim, worker-specific output isolation, finite driver/error closure and full
scientific replay/audit remain responsibilities of the integrated launcher.
This building block alone cannot launch or qualify an algorithm.

One bounded 120-second new IO check exercises exact binary recovery, original
3414 tiny reads, mixed streams across block boundaries, maximum data size,
truncation/corruption negatives and the pre-read ceiling in RAM-backed files.
A separate 60-second new OS check transfers locks into four actual Phase-only
read-only namespaces on the four assigned CPUs, verifies external exclusion,
duplicate-lane and early-release refusal, then closes all children and locks.
These are new implementation checks, not old vehicle/solver/runtime retries,
not disk-durability qualification, and not algorithm starts or formal trials.
The joined writer is also exercised once through the actual original output
boundary and derived 16 GiB quota in an isolated RAM filesystem. Exact bytes,
debits, shrinking hold, fsync and decode are checked; this cannot qualify host
disk durability, the rest of the 80 MiB pool or the complete vehicle lifecycle.
The exact existing client body is derived with a mandatory console argument,
pre-read bound and new journal close; original model/solver logic is untouched.
`QuotaFile` uses the original output boundary, a cold shrinking byte hold and
read-only-fd fsync; its bytes still count against the existing 80 MiB IO pool.
Before model launch this client must be selected by the full driver, included
in the full source recovery and independently
verified with the complete scientific lifecycle. No passed gate is invented.

Retain sources, full check scripts/reports and all historical inputs. Publish
this round once to new Git/Release and actually verify blob/block/member/whole/
index bytes. RAM transport has no disk duplicate or cleanup credit. Late
checkpoint records are LOCAL; no recursive reseal or automatic continuation.
