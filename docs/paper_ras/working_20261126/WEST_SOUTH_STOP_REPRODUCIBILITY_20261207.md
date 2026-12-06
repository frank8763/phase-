# Reproducing the west and south stopped-root comparisons

Rebuild the west negative root from the sealed 6,025-step tape and the south positive root from the sealed 6,100-step tape. Use the respective phase and original axis projections. The west arms share the archived current observation and first native replies. Later decisions use the arm's own causal measurement. Keep the 0.15 m physical and 0.24353421020226934 m prediction floors, full 2,200-step brake and actuator, root, contact and self checks.

| Artifact | Git commit | Independent Release |
|---|---|---|
| Prior manuscript | `15162a606` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2769-refreshed-root-claim-review-readout-20261206) |
| Original two-root screen | `70706d9e9` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2772-south-readout-west-screen-readout-20261206) |
| South physical refresh and original disposition | `4b3dced6b` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2773-south-positive-stationary-refresh-readout-20261206) |
| South causal audit and endpoint | `f4d12a46e` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2775-south-refresh-audit-recovery-readout-20261206) |
| West complete five-arm ledger | `e9532f4b0` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2774-west-negative-five-arm-summary-20261206) |
| RP-CCR | `e90222fc2` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2774-west-negative-five-arm-rp-ccr-20261206) |
| RP-CCR-AXIS | `c375b294d` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2774-west-negative-five-arm-rp-ccr-axis-20261206) |
| RPP | `6dfd3b2f1` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2774-west-negative-five-arm-rpp-20261206) |
| DWA | `842d0bdeb` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2774-west-negative-five-arm-dwa-20261206) |
| MPPI | `8956265f4` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2774-west-negative-five-arm-mppi-20261206) |

| Method | Outcome | Motion steps | Wait steps | Stopped distance (m) | Reused / live replies |
|---|---|---:|---:|---:|---:|
| RP-CCR | Strict arrival | 7,100 | 1,500 | 0.440 | 1 / 7 |
| RP-CCR-AXIS | Safety refusal | 80 | 1,500 | 6.022 | 1 / 3 |
| RPP | Strict arrival | 6,600 | 1,500 | 0.340 | 1 / 6 |
| DWA | Safety refusal | 7,880 | 1,500 | 1.970 | 1 / 14 |
| MPPI | Safety refusal | 80 | 0 | 6.070 | 4 / 0 |

The equal-budget RP-CCR arms share 7,605 exact recorded samples and 25 identical-input candidate requests. Their first realized control difference is at step 7,606. At step 7,525, the same 400-step request produced actor clearance bounds of 0.289267 m for full RP-CCR and -0.030747 m for axis-only. The audit found 1 admission changes over the matched candidate set.

The original south V2773 physical refresh completed before an import failure in the separate causal audit. Its original physical audit uses an inherited north-offset label. The sealed task, phase and source manifest identify the south tape. V2775 uses that exact tape and the original south brake authority. Preserve both dispositions and the original two-root screening ledger.

For each west tape, compare the Release index to the source and terminal hashes, verify the full-state replay, then reconstruct the native-reply consumption and original causal and clearance audit.

[Archive verifier](../../../experiments/v2725_north_reproduction_package/verify_archive.py)
