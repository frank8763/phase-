# Future native callback slot predicate

MuJoCo3.9.0 public getters inspect cached Python handles. The native globals are
separate. In particular set_mju_user_malloc(None) and set_mju_user_free(None)
clear their cached handle in the inspected upstream source without assigning
the corresponding native global. A None getter result alone therefore cannot
establish a NULL native function pointer. No such stale pointer was observed
in the installed runtime in this scope.

native_callbacks.py adds an unselected necessary predicate for future genuine
source binding. It preserves runtime_domain.validate and additionally reads
twelve eight-byte callback globals, including mju_user_error, from the own
process's already mapped, exact-SHA libmujoco.so.3.9.0. It performs no dlopen,
ctypes call, mutation or callback invocation. The descriptor file (scope V2322_NATIVE_CALLBACK_EXTERNAL_ELF, path/bytes/SHA)
must be in the recovered immutable core and is actually read through guard.pinned. It requires CPU2, the active
source guard and its owner; the function revalidates both actual original lock descriptors before and after
its read; the qualified owner must retain the original isolation. Native BSS addresses are derived
from pinned ELF64 dynamic symbols and writable PT_LOAD ranges. Mapping
device/inode/path and readable writable containment are checked before pread.
Any missing/mismatched/nonzero slot refuses. No reset-to-None operation is used.

This scope parses the installed ELF without loading it. Pure byte/mapping
tests use explicitly synthetic words/maps and do not inspect native pointer
values. The full validate function is never called. This predicate is not
selected into any existing closed source, initializer, driver or qualification.
It does not establish all library semantics, pending PyErr unreachability,
absence of custom collision callbacks, global error sizes, writer durability,
replay or independent audit. It grants no model or scientific authority.

Preparation remains4MiB. First independently recover the obsolete V2245
completed pure IO helper from its actual old Git and full old Release/index,
then delete only its SHA-size-mtime-device-inode-nlink exact noncurrent/
nonanchor identity, reclaiming12288 preparation bytes with global credit0.
New module <=8192 allocated bytes and this protocol <=4096 reuse that space.
All current inputs/anchors and old candidates stay. New code/results go to
one new Git/Release, actual block/member/whole/index SHA readback, RAM transport.
No old source qualification, library/solver query, codec/corpus or physical
round is retried. Formal0/48 and all old denominators remain unchanged.
