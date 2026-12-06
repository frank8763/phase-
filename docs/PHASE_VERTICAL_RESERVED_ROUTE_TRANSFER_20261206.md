# Shared reserved route in the vertical dynamic corridor

The revised route adds a local 0.08 m planning reserve to address the west-phase tracking error near the partition. The map, endpoints, execution gates and route controller are common to the original and revised runs. The revised route passed the complete static reference qualification. The vehicle reached the strict goal at 0.333055 m terminal distance, with 11,780 recorded and exactly replayed steps, zero bad contacts, 2,200 steps of final braking, and zero rejections across 1,916 nominal prediction decisions. [Static reference and prediction readback](https://github.com/frank8763/phase-/releases/tag/phase-v2579-vertical-local-reserve-static-reference-summary-20261206)

| Original actor phase | Route | Physical steps | First refused decision | Predicted static brake (m) | Predicted actor brake (m) | Terminal distance (m) | Outcome |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| East | Original | 7,080 | 4,880 | 0.305971 | 0.241501 | 5.819964 | Safety refusal |
| East | Reserved | 7,080 | 4,880 | 0.306037 | 0.241512 | 5.819981 | Safety refusal |
| West | Original | 7,110 | 4,910 | 0.313601 | 0.240977 | 5.798630 | Safety refusal |
| West | Reserved | 7,110 | 4,910 | 0.313692 | 0.241026 | 5.798715 | Safety refusal |

Within each phase the original and reserved reference trajectories matched exactly for the first 4,705 recorded states, including actuation and actor pose. All revised runs completed the full 2,200-step brake and passed exact replay and independent physical and causal audits. The refusal remained at the same step in each phase. At that decision only the dynamic brake forecast missed the 0.243534 m threshold. These two route-transfer checks contribute zero formal tasks. [Dynamic pair readback](https://github.com/frank8763/phase-/releases/tag/phase-v2580-vertical-reserved-route-dynamic-transfer-summary-20261206)
