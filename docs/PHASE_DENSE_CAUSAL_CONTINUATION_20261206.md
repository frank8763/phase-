# Denser causal continuation on two transferred B crossings

The spatially shifted cases share the same physical course and sensing seed within each pair. The original method used 32-beam noisy scans and a short or fixed-duration continuation under a bounded speed and acceleration forecast. The new method retains the actual scan cadence and adds a denser causal history under a declared periodic class, along with goal-aware duration selection. Both use the original physical, predictive, state-replay and complete-stop rules.

| Crossing shift | Original arm terminal distance m | Dense arm terminal distance m | Dense physical classification | Common native steps |
| --- | ---: | ---: | --- | ---: |
| −0.30 m | 2.339 | 0.306 | arrival | 3475 |
| +0.30 m | 1.727 | 0.092 | arrival | 3465 |

![Measured goal distance in the two shift conditions](figures/v2391_dense_causal_continuation.png)

At −0.30 m, the new policy first changed the issued request at native step 3475. It selected 2,600 forward steps and a full 2,200-step stop. For that same motion, the broad forecast gave 0.219369 m and the dense periodic forecast gave 0.280940 m. The predictive acceptance floor remained 0.243534 m.

At +0.30 m, the new policy first changed the issued request at native step 3465. It selected 2,100 forward steps and a full 2,200-step stop. For that same motion, the broad forecast gave 0.227286 m and the dense periodic forecast gave 0.275340 m. The predictive acceptance floor remained 0.243534 m.

This comparison supports conclusions about the declared periodic actor class and these two shifted development cases. The broader question of independent task-population performance remains open. The original stored baselines and technical censors are preserved. The formal comparison receives zero additional assignments. [Original paired results](PHASE_OVERNIGHT_MECHANISM_RESULTS_20261206.md)
