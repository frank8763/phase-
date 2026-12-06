# Reproducing the north offset refreshed-root comparison

All five methods share the archived phase, measured 8,300-step prefix, public map, signed route, noise stream, original footprint and controller clock of 0.01 s per native step. Each method acquired its own causal lidar after the shared prefix. The final 2,200-step brake, prediction floor 0.24353421020226934 m and physical floor 0.15 m were inherited.

| Input or result | Verified Release |
|---|---|
| Prior manuscript and speed rule | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2762-certified-speed-paper-readout-readout-20261206) |
| Matched speed admission | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2763-certified-speed-matched-admission-readout-20261206) |
| Screen at step 6,100 | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2758-pilot-positive-stopped-root-screen-readout-20261206) |
| Original stationary refresh | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2761-north-positive-causal-refresh-readout-20261206) |
| Independent causal recovery audit | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2764-stationary-refresh-audit-recovery-readout-20261206) |
| Screen at step 8,300 | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2765-refreshed-root-native-entry-readout-20261206) |
| Five-arm continuation ledger | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2766-refreshed-north-five-arm-summary-20261206) |
| RP-CCR | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2766-refreshed-north-five-arm-rp-ccr-20261206) |
| RP-CCR-AXIS | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2766-refreshed-north-five-arm-rp-ccr-axis-20261206) |
| RPP | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2766-refreshed-north-five-arm-rpp-20261206) |
| DWA | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2766-refreshed-north-five-arm-dwa-20261206) |
| MPPI | [Verified archive](https://github.com/frank8763/phase-/releases/tag/phase-v2766-refreshed-north-five-arm-mppi-20261206) |

The frozen continuation source commit is `9e422d7eb287bd325033f4f978a8e696d466c852`. The continuation ledger identifies outcome and archive for every assignment. V2761 executed and physically audited the stationary refresh before a causal audit import failure. V2764 recovered that independent causal audit and halted during proposer startup. V2765 completed the first endpoint queries. Preserve both original failure records and the V2761 and V2765 anchors.

| Method | Outcome | New motion steps | New wait steps | Stopped distance (m) | Reused / live replies |
|---|---|---:|---:|---:|---:|
| RP-CCR | Strict arrival | 7,180 | 0 | 0.376 | 1 / 4 |
| RP-CCR-AXIS | Safety refusal | 0 | 2,000 | 6.014 | 1 / 4 |
| RPP | Bounded nonarrival | 6,300 | 0 | 0.648 | 1 / 3 |
| DWA | Safety refusal | 335 | 0 | 5.927 | 1 / 6 |
| MPPI | Bounded nonarrival | 160 | 0 | 6.005 | 4 / 12 |

| Method | Recorded steps | Exact replay steps | Minimum physical clearance (m) | Causal reserve (m) |
|---|---:|---:|---:|---:|
| RP-CCR | 17,680 | 17,680 | 0.309677 | 0.040962 |
| RP-CCR-AXIS | 12,500 | 12,500 | 0.309677 | 0.104790 |
| RPP | 16,800 | 16,800 | 0.309677 | 0.289590 |
| DWA | 10,835 | 10,835 | 0.309677 | 0.091483 |
| MPPI | 10,660 | 10,660 | 0.309677 | 0.148626 |

Start with the source manifest, `ASSIGNMENTS.json` and the independently read Release index. Validate the compressed archive, block and member hashes. Reuse the original native replies, and match the archived first root observation and brake proof before checking the subsequent decision log. The measured `NATIVE_TRACE.npz`, `REPLAY.json` and both independent audits bind each terminal scope.

[Standard archive verifier](../../../experiments/v2725_north_reproduction_package/verify_archive.py)

The [RPP terminal commitment evidence](REFRESHED_RPP_TERMINAL_EVIDENCE_20261207.md) binds the original native reverse reply and the saved forward duration bank. [Verified terminal diagnostics](https://github.com/frank8763/phase-/releases/tag/phase-v2768-refreshed-rpp-terminal-bank-readout-20261206)
