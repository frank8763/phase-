# V2281 strong-comparison evidence table

The V2281 primary endpoint is strict whole-task arrival. Engineering evidence quality is reported separately from that endpoint.

| Method | Formal tasks | Arrivals | Technical censors | Entry failures | Valid refusals | Unexecuted | Binding mismatches | Complete record/replay/audit | Scientific endpoint usable |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| RP-CCR | 8 | 0 | 8 | 4 | 0 | 0 | 0 | 8 | no |
| DWA | 12 | 0 | 12 | 0 | 0 | 0 | 4 | 8 | no |
| RPP | 12 | 0 | 12 | 0 | 0 | 0 | 4 | 8 | no |
| MPPI | 12 | 0 | 12 | 0 | 0 | 0 | 4 | 8 | no |

## Interpretation

RP-CCR has eight closed development tasks with complete records, exact replay and independent audit. All eight are technical censors with zero strict arrivals. common_09-common_12 were each attempted at the declared origin and each ended as a bounded analytical entry failure with zero physics steps and zero solver replies.
RPP and MPPI have 12 recorded formal attempts and zero strict arrivals. Their common_01-common_08 records have exact task-origin binding, complete replay and independent audit. common_09-common_12 preserve full physical records but use the legacy origin rather than the declared 0.1 m start offset, so those four per method are binding-mismatch evidence censors and are excluded from complete-evidence summaries.

DWA has the same 12 recorded attempts. Its common_01-common_08 records are complete evidence. common_09-common_12 retain the same origin-binding mismatch and cannot support a paired scientific endpoint.

RP-CCR's live mapping qualification is separate evidence. It passed 12 live solver replies, 2,212 recorded native steps, exact replay and independent audit. That capability result is not a formal task arrival.

The paired confidence interval and McNemar test are not estimable for strict arrival because every registered formal result is a technical censor with zero arrivals.
