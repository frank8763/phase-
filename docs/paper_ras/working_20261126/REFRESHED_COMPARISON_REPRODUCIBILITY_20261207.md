# Reproducing the south continuations and west follow-ups

Use the south 8,300-step measured anchor and the respective archived west 6,025-step and 7,525-step roots. The first proposals and phase, route, actuator and observation bindings are part of each archived scope. Retain the original 2,200-step brake and the 0.15 m physical and 0.24353421020226934 m prediction gates.

| Scope | Git commit | Independent Release |
|---|---|---|
| Prior manuscript | `4ba5b9a8f` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2776-west-and-south-paper-readout-readout-20261206) |
| South refreshed root and recovered causal audit | `f4d12a46e` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2775-south-refresh-audit-recovery-readout-20261206) |
| West matched certified-speed ledger | `6c6178f83` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2780-west-certified-speed-continuation-summary-20261206) |
| West certified speed RP-CCR | `b23ecff52` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2780-west-certified-speed-continuation-rp-ccr-20261206) |
| West certified speed RP-CCR-AXIS | `273825611` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2780-west-certified-speed-continuation-rp-ccr-axis-20261206) |
| West post-wait MPPI technical disposition | `352d90bd8` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2781-west-mppi-shared-wait-continuation-mppi-20261206) |
| West post-wait MPPI measured tape and audit interface failure | `e40e3aaf5` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2784-west-mppi-path-recovery-mppi-20261206) |
| West post-wait MPPI completed causal audit | `b469539f8` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2785-west-mppi-sealed-causal-audit-audit-20261206) |
| South RPP saved duration screen | `02cc7b63f` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2783-south-rpp-terminal-bank-readout-20261206) |
| South complete five-arm ledger | `440e79235` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2779-south-refreshed-five-arm-summary-20261206) |
| RP-CCR | `c0a23ad8a` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2779-south-refreshed-five-arm-rp-ccr-20261206) |
| RP-CCR-AXIS | `6a9553567` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2779-south-refreshed-five-arm-rp-ccr-axis-20261206) |
| RPP | `76a376c94` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2779-south-refreshed-five-arm-rpp-20261206) |
| DWA | `632258628` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2779-south-refreshed-five-arm-dwa-20261206) |
| MPPI | `c48e579fc` | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2779-south-refreshed-five-arm-mppi-20261206) |

| Method | Outcome | Motion steps | Wait steps | Stopped distance (m) | Reused / live replies |
|---|---|---:|---:|---:|---:|
| RP-CCR | Strict arrival | 7,260 | 0 | 0.396 | 1 / 5 |
| RP-CCR-AXIS | Strict arrival | 7,260 | 0 | 0.390 | 1 / 4 |
| RPP | Bounded nonarrival | 6,300 | 0 | 0.602 | 1 / 3 |
| DWA | Bounded nonarrival | 5,890 | 0 | 2.179 | 1 / 11 |
| MPPI | Bounded nonarrival | 800 | 0 | 5.957 | 1 / 14 |

The equal-budget RP-CCR arms share 8,469 exact recorded samples and four identical-input candidate requests. Their first realized control difference is at step 8,470. At step 8,300, the same 400-step request produced actor clearance bounds of 0.296679 m for full RP-CCR and 0.006566 m for axis-only. This request was the sole admission change in the matched candidate set. Both arms arrived with the same motion count.

The west speed rule added at most one complete 0.10 m/s certificate at each originally admitted 0.08 m/s request. Each method retained the original safety tests and the same per-request allowance.

| Certified-speed arm | Outcome | Motion steps | Wait steps | Stopped distance (m) | Extra proofs / used |
|---|---|---:|---:|---:|---:|
| RP-CCR | strict arrival | 5,800 | 1,500 | 0.352 | 5 / 5 |
| RP-CCR-AXIS | safety refusal | 80 | 1,500 | 6.022 | 1 / 0 |

The original west RPP arm used 6,600 motion steps and stopped at 0.340 m. The speed arms are a separate development comparison on this measured stop.

Reconstruct the west MPPI follow-up from the shared 7,525-step prefix. The V2784 archive contains the physical tape with 1,520 motion steps and a 2,200-step brake. The V2785 archive contains the byte-exact decision reconstruction, lidar audit and observed safety refusal 5.922 m from the goal. Use the V2781 and V2784 archives for both original technical censors. The original five-arm west outcomes retain their original start and dispositions.

For the south RPP duration screen, reuse the archived native reply at steps 8,300, 10,400 and 12,500. Apply all seven recorded duration choices with the full 2,200-step terminal brake. Of 21 predicted candidates, 18 were eligible and zero met the strict terminal pose gate. Keep the reverse reply and standalone brake at step 14,600 in the record.

Replay and independent audit records remain with the original continuation archives. The original technical recovery scope and measured anchors are retained.

[Archive verifier](../../../experiments/v2725_north_reproduction_package/verify_archive.py)
