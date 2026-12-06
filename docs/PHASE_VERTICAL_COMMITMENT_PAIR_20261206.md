# East-phase commitment comparison in the vertical corridor

The longer certified motion blocks reached the goal from a stopped state in one measured dynamic condition. The five-step policy stopped 5.710 m from the goal after its next complete brake forecast fell below the common prediction floor. This is a paired development result for the commitment rule on one phase of the vertical corridor.

| Measurement | Three longer blocks, V2567 with V2569 supplemental audit | Five-step comparator, V2571 |
| --- | ---: | ---: |
| Shared trajectory before the intervention, native steps | 13,715 | 13,715 |
| Motion after the shared stop, native steps | 6,884 | 130 |
| Final brake, native steps | 2,200 | 2,200 |
| Total recorded and replayed native steps | 22,799 | 16,045 |
| Terminal goal distance, m | 0.348042 | 5.709993 |
| Minimum measured clearance, m | 0.236049 | 0.271222 |
| Bad contacts | 0 | 0 |
| Maximum state and control replay error | 0 | 0 |
| Original result ledger | Technical censor | Safety refusal |
| Supplemental strict-arrival evidence | Passed | — |

The recorded initial history, state, measured actuator response and command contents, noisy range packets, and contacts match through native step 13,845, including the first 130 motion steps after the shared stop. Logger wall-clock timestamps differ between the two executions. On the next five-step request, the predicted actor clearance over motion plus the full brake was 0.240675 m. The stand-alone brake at the same measured state was 0.244369 m, above the 0.243534 m prediction floor, and the comparator executed it to completion.

The original long-block independent audit paired the minimum predicted clearance with the maximum pose displacement anywhere in the block. The resulting first-block reserve was −0.022526 m. The supplemental audit recomputed the reserve with prediction and displacement aligned at each recorded native step. The minimum was +0.014044 m against the same 0.15 m physical floor. It also reproduced the recorded control, verified actor coverage and all 4,560 range packets, and confirmed the terminal pose and stationary tail. The original technical censor remains in the ledger. Neither the paired comparison nor the supplemental audit adds formal tasks. The west phase still lacks a matching passage comparison. The result supports a mechanism claim about commitment length under this scene and forecast. Overall algorithm rankings require matched full-route tests across independent conditions.

Remote evidence includes the [original long-block run](https://github.com/frank8763/phase-/releases/tag/phase-v2567-vertical-east-committed-suffix-east-physical-20261206), the [supplemental audit](https://github.com/frank8763/phase-/releases/tag/phase-v2569-vertical-east-pointwise-authority-supplemental-audit-20261206), and the [five-step comparison](https://github.com/frank8763/phase-/releases/tag/phase-v2571-vertical-east-matched-short-suffix-summary-20261206).
