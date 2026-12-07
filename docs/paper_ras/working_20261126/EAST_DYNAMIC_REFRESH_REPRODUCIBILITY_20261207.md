# Reproducing the east dynamic refreshed-root comparison

Use the original east positive phase, map, route, noise stream and measured 8,255-step prefix. Validate the source hashes, original first replies and standalone brake proofs before reproducing any arm. The original 0.15 m physical floor, 0.24353421020226934 m prediction floor, 24-decision budget, 24,000-step motion budget and final 2,200-step brake apply per arm.

Frozen continuation source commit `07020e469c579b736d334899d5a72202ba527c90`.

| Input or result | Git | Independent Release |
|---|---|---|
| Original paper binding error | `c87ca48fa` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2800-east-refreshed-paper-radius-original-exit-20261206) |
| Prior manuscript | `9b0ea6dae` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2795-east-static-correction-paper-readout-20261206) |
| Prior measured east pair | `e97a10918` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2734-east-dynamic-paired-transfer-summary-20261206) |
| North refreshed comparison | `9547136bb` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2766-refreshed-north-five-arm-summary-20261206) |
| East stationary refresh and original screen error | `f7848af9b` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2796-east-dynamic-stationary-refresh-readout-20261206) |
| East refreshed endpoint screen | `df2759f12` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2797-east-refreshed-native-screen-readout-20261206) |
| East five-arm ledger | `d6ab3311a` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2798-east-refreshed-five-arm-summary-20261206) |
| RP-CCR | `ddc9d3fb6` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2798-east-refreshed-five-arm-rp-ccr-20261206) |
| RP-CCR-AXIS | `450565d96` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2798-east-refreshed-five-arm-rp-ccr-axis-20261206) |
| RPP | `a293d029c` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2798-east-refreshed-five-arm-rpp-20261206) |
| DWA | `14e6957a6` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2798-east-refreshed-five-arm-dwa-20261206) |
| MPPI | `d4c60f8af` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2798-east-refreshed-five-arm-mppi-20261206) |

| Method | Outcome | Exact replay steps | Min. measured clearance (m) | Min. causal reserve (m) |
|---|---|---:|---:|---:|
| RP-CCR | Bounded nonarrival | 17,795 | 0.311489 | 0.043218 |
| RP-CCR-AXIS | Safety refusal | 12,455 | 0.311489 | 0.105920 |
| RPP | Strict arrival | 17,555 | 0.311489 | 0.112007 |
| DWA | Safety refusal | 10,615 | 0.311489 | 0.129263 |
| MPPI | Safety refusal | 10,855 | 0.311489 | 0.087209 |

V2796 retains the original screen write error and the audited stationary tape. V2797 retains the completed zero-motion screen. V2798 retains the five conditional assignments. The earlier V2734 phase pair remains a separate development ledger.

[Standard archive verifier](../../../experiments/v2725_north_reproduction_package/verify_archive.py)

The original task uses a 0.34 m reference stop radius. The frozen physical classifier uses a 0.45 m stopped-distance threshold and a 0.15 rad heading threshold. Figure 17 marks the physical classification threshold. The original paper readout stopped before rendering when it expected the two distance values to coincide.

## Conditional terminal correction

The shared analysis band admitted only the original full RP-CCR nonarrival at step 17,795. Its measured position met the original strict distance gate and its heading missed the strict heading gate. The saved screen tested eight arcs, each with the original 2,200-step brake. It selected 0.06 m/s and 0.04545454545454545 rad/s for 320 steps.

| Component | Predicted | Measured |
|---|---:|---:|
| Stopped distance (m) | 0.264858 | 0.263761 |
| Stopped heading error (rad) | 0.092846 | 0.096733 |

The correction interval had 0.871545 m minimum measured clearance and 0.679489 m minimum causal reserve. Both independent audits and 20,315-step exact replay passed, with actor coverage and actuator errors of zero. The original five-arm ledger and conditional continuation have separate denominators.

[Saved candidate screen](https://github.com/frank8763/phase-/releases/tag/phase-v2802-east-dynamic-terminal-bank-readout-20261206) · [Measured continuation and audits](https://github.com/frank8763/phase-/releases/tag/phase-v2803-east-dynamic-forward-correction-readout-20261206)
