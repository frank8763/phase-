# Matched motion and braking evidence

In these four saved decisions, each full and axis-only pair shares the candidate's measured input and exact predicted pose and control hashes. Both motion bounds exceed the common 0.24353421020226934 m actor floor. During the complete 2,200-step brake only the full forecast clears the floor. The original measured outcomes stay attached to each pair.

| Layout and actor phase | Decision step | Motion steps | Motion bound, full / axis (m) | Braking bound, full / axis (m) | Original outcomes, full / axis |
|---|---:|---:|---|---|---|
| [Shifted-west north, east](https://github.com/frank8763/phase-/releases/tag/phase-v2847-shifted-west-arrival-segments-segments-20261206) | 4,300 | 400 | 1.138115 / 1.071941 | 0.247432 / 0.180065 | Arrival / safety refusal |
| [North offset, negative](https://github.com/frank8763/phase-/releases/tag/phase-v2845-offset-north-arrival-segments-segments-20261206) | 3,800 | 160 | 0.691191 / 0.685771 | 0.305151 / 0.221693 | Arrival / safety refusal |
| [North staggered, positive](https://github.com/frank8763/phase-/releases/tag/phase-v2841-staggered-refusal-segments-segments-20261206) | 3,290 | 5 | 0.269369 / 0.269369 | 0.243744 / 0.242913 | Safety refusal / safety refusal |
| [North staggered, negative](https://github.com/frank8763/phase-/releases/tag/phase-v2843-staggered-negative-segments-segments-20261206) | 3,160 | 160 | 0.317008 / 0.317008 | 0.245382 / 0.217662 | Arrival / arrival |

The two phase pairs with different full and axis-only outcomes are the two additional arrivals in the registered six-layout, twelve-phase comparison. RPP also reached the strict goal in the north offset negative phase. These paired observations describe the development layouts. Transfer to unseen layouts remains open.

[Six-layout method outcomes](DYNAMIC_METHOD_DISPOSITIONS_20261207.md)
