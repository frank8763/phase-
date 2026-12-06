# Reproducing the north dynamic comparisons

## Study inputs

The north shifted-west opening is one layout with two obstacle phases. The stationary anchor for each phase has 2,200 native steps from the natural reset. Both phases use the same public route and geometry and a 0.01 s native timestep. The moving obstacle has a 0.10 m radius. Its center follows (x(t)=-1.60+1.10sin(0.065t+phi)) m at (y=1.32) m. The online predictor uses the registered public strip (yin[1.00,1.64]) m and causal observations. The equation describes the simulation and retrospective checks.

| Phase | Initial phase (phi) (rad) | Lidar seed | Stationary-tape Release |
|---|---:|---:|---:|
| East | (pi/2) | 10060229 | 471265519 |
| West | (3pi/2) | 10060230 | 471268086 |

The original east stationary causal auditor import failure is retained. The same tape subsequently passed the audit under an isolated import binding. [East stationary tape](https://github.com/frank8763/phase-/releases/tag/phase-v2708-north-stationary-full-stop-horizontal-east-limit-full-stop-20261206) · [East audit of the original tape](https://github.com/frank8763/phase-/releases/tag/phase-v2709-north-stop-audit-continuation-east-audit-20261206) · [West stationary tape](https://github.com/frank8763/phase-/releases/tag/phase-v2709-north-stop-audit-continuation-west-full-stop-20261206)

## Archive verification

Use the Git snapshot recorded in the cohort or slot receipt. Each Release has `ROUND.tar.gz` and `ROUND.INDEX.json`. The index contains the compressed archive SHA-256, byte count, block hashes and the hash and size of every member. The receipt adds the Git commit, exact Git blob hashes, index hash and Release ID. Keep the Git commit and Release locator together when citing a result. Amendments and resumed uploads have their own receipts. [Short-cap summary](https://github.com/frank8763/phase-/releases/tag/phase-v2716-north-matched-shorter-commitment-summary-20261206) · [Original east intermediate-cap RPP archive](https://github.com/frank8763/phase-/releases/tag/phase-v2719-north-mid-commitment-east-rpp-20261206)

For a downloaded archive, verify the index and archive against the corresponding receipt before unpacking selected members. Use Python 3 and the standard-library verifier provided with this supplement.

```sh
python3 experiments/v2725_north_reproduction_package/verify_archive.py \
  REMOTE_CLOSURE.json ROUND.INDEX.json ROUND.tar.gz
```

## Reconstructing a result

1. Read `ASSIGNMENTS.json` and `SOURCE_READBACK.json` from the cohort summary. Check the exact source hashes and the commit recorded by the new launch. Keep the later measured-stop cohort separate from the natural-reset cohorts.
2. Read `RESULT.json`, `REPLAY.json`, `INDEPENDENT_AUDIT.json` and `TRAJECTORY_AUDIT.json` from each executed slot. A strict arrival requires the position, heading, stopped-speed and evidence gates. For each cohort keep every registered slot, including the technical censors and unexecuted assignments. The intermediate cohort contains ten original slots distributed across V2719 and V2722. V2722 reused the five already executed records and continued the five untouched assignments.
3. To reconstruct a matched decision, compare the native-state, control, contact and lidar prefixes. Match the observation SHA and native proposal in `NATIVE_REPLIES.jsonl`. Then compare the requests and predicted pose and control hashes in `DECISIONS.jsonl` at the first differing admission. At the east intermediate-cap decision, use native step 4,300 and the common 400-step candidate with the full 2,200-step brake. Compare the two actor bounds to the original 0.24353421020226934 m prediction cutoff and check the first actual control difference at step 4,501.
4. Keep the two stages of reproducibility explicit. The supplied archive checker verifies bytes, blocks and members. A fresh full simulation also requires the pinned Phase runtime, exact scene and measured anchors, frozen controller interfaces, read-only dependency isolation, and the original evaluation protocol. `requirements-runtime.txt` records the verified Python 3.10 environment dependencies. The checked audit scripts are named in each source freeze. [Phase migration and runtime](../../../MIGRATION.md)

The supplement records simulated verification. A fresh end-to-end restoration on an outside host remains to be independently exercised.
