# Certified speed selection in the three development layouts

Each layout contains the original two phases and keeps its verified stationary prefix, route, lidar and native proposer. Full and axis-only RP-CCR spend at most one additional complete-brake certificate per admitted original request. The original selection is retained when the faster option fails a required check.

| Layout | Phase | Adaptive arm | Outcome | New motion steps | Terminal distance (m) | Native calls (adaptive / original) | Extra proofs | Faster segments |
|---|---|---|---|---:|---:|---:|---:|---:|
| North offset | Positive | RP-CCR | Safety refusal | 1700 | 6.014 | 7 / 10 | 6 | 1 |
| North offset | Positive | RP-CCR-AXIS | Safety refusal | 1700 | 6.014 | 7 / 10 | 6 | 1 |
| North offset | Negative | RP-CCR | Strict arrival | 7560 | 0.268 | 5 / 6 | 5 | 4 |
| North offset | Negative | RP-CCR-AXIS | Safety refusal | 1700 | 6.014 | 7 / 11 | 6 | 1 |
| South | Positive | RP-CCR | Safety refusal | 1700 | 6.042 | 7 / 7 | 6 | 0 |
| South | Positive | RP-CCR-AXIS | Safety refusal | 1700 | 6.042 | 7 / 7 | 6 | 0 |
| South | Negative | RP-CCR | Strict arrival | 7560 | 0.360 | 5 / 6 | 5 | 4 |
| South | Negative | RP-CCR-AXIS | Strict arrival | 7560 | 0.360 | 5 / 6 | 5 | 4 |
| West | Positive | RP-CCR | Strict arrival | 7160 | 0.256 | 6 / 9 | 6 | 6 |
| West | Positive | RP-CCR-AXIS | Strict arrival | 7160 | 0.256 | 6 / 9 | 6 | 6 |
| West | Negative | RP-CCR | Safety refusal | 1625 | 6.075 | 7 / 7 | 6 | 0 |
| West | Negative | RP-CCR-AXIS | Safety refusal | 1625 | 6.075 | 7 / 7 | 6 | 0 |

| Comparator | Full RP-CCR only | Comparator only | Both | Neither | Unavailable |
|---|---:|---:|---:|---:|---:|
| Adaptive axis-only RP-CCR | 1 | 0 | 2 | 3 | 0 |
| Original RPP | 0 | 0 | 3 | 3 | 0 |

Motion-step reduction compares controller motion after the shared prefix when both arms reached the strict goal. Terminal distance is the position component of the strict goal.

| Layout | Phase | Adaptive arm | Comparator | Strict arrival difference | Motion steps reduced | Distance reduced (m) |
|---|---|---|---|---:|---:|---:|
| North offset | Positive | RP-CCR | Original RP-CCR | +0 | — | +0.002 |
| North offset | Positive | RP-CCR | Original RPP | +0 | — | -0.008 |
| North offset | Positive | RP-CCR | Adaptive RP-CCR-AXIS | +0 | — | +0.000 |
| North offset | Positive | RP-CCR-AXIS | Original RP-CCR-AXIS | +0 | — | +0.002 |
| North offset | Negative | RP-CCR | Original RP-CCR | +0 | +1300 | +0.084 |
| North offset | Negative | RP-CCR | Original RPP | +0 | -60 | -0.029 |
| North offset | Negative | RP-CCR | Adaptive RP-CCR-AXIS | +1 | — | +5.746 |
| North offset | Negative | RP-CCR-AXIS | Original RP-CCR-AXIS | +0 | — | -0.002 |
| South | Positive | RP-CCR | Original RP-CCR | +0 | — | +0.000 |
| South | Positive | RP-CCR | Original RPP | +0 | — | +0.009 |
| South | Positive | RP-CCR | Adaptive RP-CCR-AXIS | +0 | — | +0.000 |
| South | Positive | RP-CCR-AXIS | Original RP-CCR-AXIS | +0 | — | +0.000 |
| South | Negative | RP-CCR | Original RP-CCR | +0 | +1300 | +0.062 |
| South | Negative | RP-CCR | Original RPP | +0 | -60 | -0.033 |
| South | Negative | RP-CCR | Adaptive RP-CCR-AXIS | +0 | +0 | +0.000 |
| South | Negative | RP-CCR-AXIS | Original RP-CCR-AXIS | +0 | +1300 | +0.062 |
| West | Positive | RP-CCR | Original RP-CCR | +0 | +1620 | +0.101 |
| West | Positive | RP-CCR | Original RPP | +0 | +340 | -0.091 |
| West | Positive | RP-CCR | Adaptive RP-CCR-AXIS | +0 | +0 | +0.000 |
| West | Positive | RP-CCR-AXIS | Original RP-CCR-AXIS | +0 | +1620 | +0.101 |
| West | Negative | RP-CCR | Original RP-CCR | +0 | — | +0.000 |
| West | Negative | RP-CCR | Original RPP | +0 | — | -0.008 |
| West | Negative | RP-CCR | Adaptive RP-CCR-AXIS | +0 | — | +0.000 |
| West | Negative | RP-CCR-AXIS | Original RP-CCR-AXIS | +0 | — | +0.000 |

## Verified archive inventory

| Layout | Frozen speed source commit | Original comparison | Adaptive comparison |
|---|---|---|---|
| North offset | f38d230e94fc2a7bde024b6685c5c51580562caa | [Original ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2748-north-offset-dynamic-paired-transfer-summary-20261206) | [Speed ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2757-certified-speed-selection-pilot-summary-20261206) |
| South | dc4d7e4310ffddf161167bb2a8cb0b7d51c3cf4f | [Original ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2746-south-dynamic-paired-transfer-summary-20261206) | [Speed ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2759-south-certified-speed-transfer-summary-20261206) |
| West | d4f764ba7b9890e657926e09d2c25a8fc0beb119 | [Original ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2747-west-dynamic-paired-transfer-summary-20261206) | [Speed ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2760-west-certified-speed-transfer-summary-20261206) |

For each executed speed arm, retain the original RESULT.json, REPLAY.json, TRAJECTORY_AUDIT.json, NATIVE_REPLIES.jsonl, DECISIONS.jsonl and SPEED_SELECTION.json. The reconstructed decision log reproduces the additional proof and selection. Recover runtime and member hashes using the existing [supplemental reproduction guide](SUPPLEMENTAL_DYNAMIC_REPRODUCIBILITY_20261207.md).

The layouts were available in development. Simulated motion steps describe time in the plant. An assessment of real-time operation requires wall-clock measurements under matched workloads.
