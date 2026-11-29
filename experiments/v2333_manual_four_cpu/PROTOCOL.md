# Manual four-CPU preparation

The human cancelled the Phase automation, then explicitly requested one CPU
per algorithm and approved increasing the total Phase limit to 16 GiB.
PSF/PCBF/SCCR/PRIEST use CPU0/1/2/3 respectively. These are four distinct
physical cores. Other limits remain 224 MiB per task, 272 MiB shared serial
transport, and 512 MiB root reserve. No automation is recreated.

This new preparation implements real per-process/thread affinity and fixed
four-lane space reservations. Source precharge is 48 KiB within the existing
4 MiB preparation cap (prior charge 4,120,576 bytes). No S2152 file is added.
One finite standard-library OS check verifies four simultaneous processes,
real singleton affinities and boot/start-tick identities. Those processes are
not algorithms, models, replay, scientific audit or numerical qualification.
Their report must always say zero algorithm starts and zero formal tasks.

For a future actual group, a coordinator holds both original global locks
until all four isolated workers exit. Each worker needs its own output and
once identity, complete source recovery, complete writer/capacity evidence
and replay/auditor prerequisites. The four full task slices are reserved
before any worker starts; a shared archive lane remains serial. New group
metadata belongs within these reservations. All other Phase writers must
remain excluded. This preparation does not implement or certify that owner.

Legacy CPU2 assertions and 15 GiB quota modules are frozen and are not edited.
A future source must explicitly adopt this policy and a concurrency-aware
quota; changing only taskset or spoofing affinity queries is prohibited.
`quota.py` derives the two hash-pinned original quota bodies with only the
authorized 16 GiB assertion, assigned-CPU grant check and new base binding.
Its census charges the other three full 224 MiB slices; it does not assume
other workers have finished or reclaim their unused slices. The caller must
provide actual own-output allocation and a group coordinator reservation.
Old once/completion/source windows remain closed. SCCR/PRIEST old full-stop
refusals and PSF/PCBF recording/admission failures remain visible. No codec,
layout, acceptance threshold, old qualification or old solver is retried here.

Current entry prerequisites are unresolved. This preparation must never be
reported as starting any of the four algorithms or completing their 48 tasks.
