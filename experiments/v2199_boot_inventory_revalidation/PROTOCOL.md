# Fresh-boot exact existing inventory revalidation, no new credit

One CPU5/nice19/thread1/GPUhidden120s read-only pass. Verify all702 rows of the
original V2181 closed-band inventory, every saved proof SHA and exact root member
sets, plus the immutable V2184 closed preparation inventory. Read link text
without following symlinks; compare SHA/size/allocated/mtime/device/inode and kind.
Aggregate all mismatches; do not silently replace the old inventory on this boot.
No old Source qualification, replay, audit, archive, HTTP, deletion or reseal.

Purpose is a necessary fresh-boot gate for future new work, not repeating a
closed scientific experiment. Original credit is not counted a second time.
Baseline14873092096/global15GiB/task224/IO272/root512 remain unchanged. Parent
S2152+S2181 <=2MiB; existing S2152 32KiB precharge, no new run root. Output<=16KiB.
Any mismatch refuses reuse of that exact inventory for admission; content-only
equality is insufficient to certify an old inode-bound cleanup or credit check.
No fake state or raw original/native/model/FFI execution. Old120/20/new8 unchanged.
