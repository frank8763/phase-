# Complete installed NumPy Python/native file domain, static only

One CPU5/nice19/thread1/GPUhidden120s file-read/readelf pass. No NumPy import,
constant-array query, DLL load, constructor, original module/model or Source.
Preserve the earlier once-only loaded snapshot; do not rerun its worker.

Derive installed NumPy root and interpreter from the saved actual readonly
snapshot. Pin every ordinary.py and ELF.so beneath that NumPy root, including
previously unloaded polynomial/random/test modules. Reverify every file in the
loaded snapshot. Read DT_NEEDED/SONAME/RPATH/RUNPATH of all NumPy ELFs plus all
previously mapped ELFs; recursively resolve using their explicit origin paths,
observed SONAME/name identity and conda/lib + system library directories.
Record every edge and unresolved name; no ldd or executable library probing.

Static closure of this DECLARED ELF set is not proof of all future dlopen,
environment-wide dependencies, original import alias correctness or portability.
Future actual owner must verify current identities and refuse unexpected mappings
before original model work. Library bytes are not copied or remotely backed up;
future Source must include the exact environment proof as a member.

One attempt; preserve unresolved/failure outcome rather than append one import
and retry. Output<=192KiB, existing S2152precharge256KiB/joint2MiB unchanged.
No new run root/credit/baseline/cap reset, old120/20/new8 unchanged.
