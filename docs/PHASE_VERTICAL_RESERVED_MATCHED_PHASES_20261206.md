# Commitment length on the same reserved route in two actor phases

## Results

At both measured departure states, the long-commitment arm reached the strict goal. The matched five-step arm completed a safe brake after its next motion-and-brake certificate was refused. Within each phase, the arms used the same public route, measured start, fixed command sequence, causal actor envelope, and terminal-extension rule. The two paired experiments are development results from one scene and two actor phases.

| Phase | Measured departure step | Exact common prefix | Long arm | Five-step arm | Final distance difference |
| --- | ---: | ---: | --- | --- | ---: |
| East | 11,715 | 13,000 steps | Strict arrival at 0.415595 m, 23,752 recorded steps | Safety refusal at 5.297803 m, 15,200 recorded steps | 4.882209 m |
| West | 6,915 | 8,190 steps | Strict arrival at 0.415367 m, 18,953 recorded steps | Safety refusal at 5.307179 m, 10,390 recorded steps | 4.891812 m |

The short arms drove 1,285 and 1,275 steps from their respective departures, then stopped for all 2,200 steps. Their next actor-brake forecasts were 0.242614 m in the east and 0.241298 m in the west, below the registered 0.243534 m prediction floor. Their current zero-motion brakes remained admissible. Both long arms completed three motion commitments, a complete brake, and the 180-step terminal extension with another complete brake. Across the four runs, the lowest recorded net clearance was 0.297666 m. All four runs had zero bad contacts, exact numerical replay, and passed independent physical and causal audits.

## Methods

The shared reserved route passed the static reference and the full reference brake prediction screen before dynamic use. Both actor phases use the same public map, model, thresholds, noisy sensing model, and static route. The physical minimum clearance is 0.15 m. At each block boundary, the policy certifies the measured root's immediate zero-motion brake and the scheduled motion followed by a complete 2,200-step brake. Long motion uses a cap of 3,400 native steps. The five-step arm changes only that commitment horizon within each phase. On the first failed gate it takes the retained full brake. Actor truth is reserved for independent coverage verification. The shared terminal rule tests fixed straight requests in order and uses the first whose complete brake satisfies the original gates and whose modeled distance is at most 0.42 m. The measured strict arrival criterion remains 0.45 m, heading at most 0.15 rad, and terminal translation at most 0.03 m/s. [Shared static reference readback](https://github.com/frank8763/phase-/releases/tag/phase-v2579-vertical-local-reserve-static-reference-summary-20261206)

## Evidence and scope

The common control suffix uses the same method in both phases. Their departure times and preceding observation histories were selected from measured phase-specific qualification windows. These results support the commitment-length mechanism under that observation and qualification protocol. They contribute zero formal assignments, and the original east route's technical censor and independent supplemental result remain separate. Broader algorithm ranking still uses the original static and dynamic registries. [East matched pair](https://github.com/frank8763/phase-/releases/tag/phase-v2593-vertical-reserved-east-commitment-pair-summary-20261206) · [West long arm](https://github.com/frank8763/phase-/releases/tag/phase-v2585-vertical-reserved-west-actual-terminal-extension-summary-20261206) · [West five-step arm](https://github.com/frank8763/phase-/releases/tag/phase-v2586-vertical-reserved-west-terminal-matched-short-summary-20261206)

For reproduction, restore the archived per-native state trace, body command log, noisy range and contact tapes for each arm, plus the registered phase task and result and audit files. `experiments/v2594_vertical_reserved_commitment_paper_readout/render.py` verifies the common prefix, recomputes the goal distances and renders the vector figure and outcome ledger. The source readback record enumerates each required Release and SHA-256.
