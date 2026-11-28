# Constructor-local import denial, software preparation only

One distinct seam: preserve complete selected definition ASTs, including dormant
function-local imports, and deny every attempted import before Python resolves
or executes an imported module. Do not alter tested V2193 or frozen originals.
Only this directory's synthetic fixture may execute. Original Adapter856 is
parsed and syntax compiled only; production execution always refuses.

Reject imports in module/class execution bodies, executable headers, dynamic
imports and declared namespace escapes. Retained function-local imports remain
IMPORT_NAME/IMPORT_FROM bytecode. Synthetic __new__ allocation and inherited
ordinary methods can execute; calling an import-bearing constructor must raise
before imported-module side effects. No fake CommandMap or original base.
These restrictions are a narrow development guard, not a Python sandbox or a
complete actual dependency/data/MRO closure. No original module/class/function,
Predictor/Allocator/geometry/FFI, Source, plant, replay or audit execution.

CPU0, nice19, thread1/GPUhidden, 120s; at most two software attempts, preserve
any first failure. Existing S2152 32KiB precharge, joint S2152+S2181 <=2MiB.
No new run root, caps, baseline or credit. Original120/20/new8 unchanged.
All files local after d6dae and sealed V2185 archive, future memberSHA needed.
