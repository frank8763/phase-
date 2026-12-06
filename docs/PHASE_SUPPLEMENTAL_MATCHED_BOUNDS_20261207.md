# Matched actor-clearance bounds in the supplemental layouts

The audit compares only requests evaluated on the same measured state, causal observation, native proposal and predicted pose and control sequence. Requests evaluated by only one arm do not enter the matched counts. Higher and lower bounds are reported separately from admission changes and strict stopped arrivals.

| Layout | Phase | Matched requests | Higher full bound | Higher axis bound | Equal bound | Different admission | Strict arrival difference |
|---|---|---:|---:|---:|---:|---:|---:|
| North Offset | Positive | 64 | 32 | 0 | 32 | 0 | +0 |
| North Offset | Negative | 7 | 4 | 0 | 3 | 1 | +1 |
| South | Positive | 43 | 26 | 0 | 17 | 0 | +0 |
| South | Negative | 11 | 4 | 0 | 7 | 0 | +0 |
| West | Positive | 17 | 5 | 0 | 12 | 0 | +0 |
| West | Negative | 44 | 19 | 0 | 25 | 0 | +0 |

North Offset positive phase shares 6,115 native samples. Full minus axis-only actor clearance ranges from +0.000000 m to +0.042253 m among matched requests. The maximum occurs at step 3,905 for a 2,100-step request. The arms considered 0 and 0 unilateral candidate keys and disagreed on the matched inputs for 0 shared keys.

North Offset negative phase shares 3,880 native samples. Full minus axis-only actor clearance ranges from +0.000000 m to +0.083457 m among matched requests. The maximum occurs at step 3,800 for a 160-step request. The arms considered 0 and 8 unilateral candidate keys and disagreed on the matched inputs for 0 shared keys.
At step 3,800, the 160-step shared request gave 0.305151 m in full RP-CCR and 0.221693 m in the axis-only arm.

South positive phase shares 6,100 native samples. Full minus axis-only actor clearance ranges from +0.000000 m to +0.113635 m among matched requests. The maximum occurs at step 3,800 for a 2,100-step request. The arms considered 0 and 0 unilateral candidate keys and disagreed on the matched inputs for 0 shared keys.

South negative phase shares 13,260 native samples. Full minus axis-only actor clearance ranges from +0.000000 m to +0.058391 m among matched requests. The maximum occurs at step 3,800 for a 800-step request. The arms considered 0 and 0 unilateral candidate keys and disagreed on the matched inputs for 0 shared keys.

West positive phase shares 13,180 native samples. Full minus axis-only actor clearance ranges from +0.000000 m to +0.108459 m among matched requests. The maximum occurs at step 3,800 for a 800-step request. The arms considered 0 and 0 unilateral candidate keys and disagreed on the matched inputs for 0 shared keys.

West negative phase shares 6,025 native samples. Full minus axis-only actor clearance ranges from +0.000000 m to +0.058421 m among matched requests. The maximum occurs at step 3,820 for a 1,600-step request. The arms considered 0 and 0 unilateral candidate keys and disagreed on the matched inputs for 0 shared keys.

The examined candidates depend on the recorded decisions and the original stopping rules. The counts describe the reviewed tapes. They do not estimate an admission probability over new inputs.

[Verified supplemental comparison ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2749-supplemental-dynamic-transfer-readout-readout-20261206)
