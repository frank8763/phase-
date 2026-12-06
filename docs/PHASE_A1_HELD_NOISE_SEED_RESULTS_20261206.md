# A1 fixed-policy transfer to lidar seed 10060108

The held lidar seed preserves the +1 s actor shift, environment, start, two observation arms, decision checkpoints and unmodified safety and arrival gates. The two physical arms completed their full 2,200-step stops, replay and independent audits.

| Held-seed arm | Whole outcome | Actual steps | Final distance (m) | Changed noisy lidar frames |
| --- | --- | ---: | ---: | ---: |
| Stationary | safety refusal | 5,700 | 2.537014 | 1,140 / 1,140 |
| Active | arrival | 9,600 | 0.322411 | 1,920 / 1,920 |

Within each arm, the earlier and held-seed trajectories contain identical native trace bytes, initial state, simulated controls and contacts. The noisy sensor frames differ. The registered decision and physical outcome therefore repeat under a changed noise realization in the same environment. The original batch summary write failed after both physical archives verified. This report recovers its summary from those archives without model integration. No new formal assignment was added.
