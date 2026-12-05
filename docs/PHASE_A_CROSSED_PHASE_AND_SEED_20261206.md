# Phase and sensing seed crossed at a fixed A1 decision rule

The original route and compiled model are shared. Both observation arms in each cell use the same initial state, first packet, action sizes and two checkpoint rule. The first cell comes from the earlier V2450 test, and the other three were registered together before measurements. Each admitted physical trial includes complete 2,200-step braking, exact full-state replay and independent audits.

| Phase advance (s) | Sensing seed | Observation arm | Actor bound at 37.5 s (m) | Actor bound at 40 s (m) | Measured outcome | Actual steps | Terminal distance (m) |
| ---: | ---: | --- | ---: | ---: | --- | ---: | ---: |
| 1 | 10060106 | stationary | 0.173392 | 0.080699 | safety refusal | 5700 | 2.537014 |
| 1 | 10060106 | active | 0.222038 | 0.249623 | arrival | 9600 | 0.322411 |
| 2 | 10060106 | stationary | 0.036475 | -0.004577 | safety refusal | 5700 | 2.537014 |
| 2 | 10060106 | active | 0.320203 | — | arrival | 9350 | 0.322414 |
| 1 | 10060107 | stationary | 0.206794 | 0.078409 | safety refusal | 5700 | 2.537014 |
| 1 | 10060107 | active | 0.221934 | 0.248195 | arrival | 9600 | 0.322411 |
| 2 | 10060107 | stationary | 0.037821 | 0.016550 | safety refusal | 5700 | 2.537014 |
| 2 | 10060107 | active | 0.307577 | — | arrival | 9350 | 0.322414 |

The original dispatcher hit an exclusive-create ledger error after the first two new cells. Their audited physical archives were already complete. The never-acquired third cell was executed once under a separate bounded scope without changing its frozen task bytes. The original failed ledger and the third cell's original unexecuted status remain in the record.

A dash marks a checkpoint without a measured causal decision. The common prediction threshold was 0.243534 m. Within a fixed phase, seed changes are compared on actual measurements; these four development conditions support case-wise interpretation and no population estimate. Formal counts are unchanged.

At +1 s the full reset archive bytes matched, the clean first-packet rays matched, and 28 noisy first-packet rays differed.
At +2 s the full reset archive bytes matched, the clean first-packet rays matched, and 28 noisy first-packet rays differed.

The following differences concern the common 37.5 s checkpoint.

| Observation arm | +2 s minus +1 s, seed 10060106 (m) | +2 s minus +1 s, seed 10060107 (m) | Seed 10060107 minus 10060106, +1 s (m) | Seed 10060107 minus 10060106, +2 s (m) |
| --- | ---: | ---: | ---: | ---: |
| stationary | -0.136918 | -0.168973 | +0.033402 | +0.001347 |
| active | +0.098165 | +0.085643 | -0.000105 | -0.012626 |
