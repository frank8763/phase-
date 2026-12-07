# North staggered opening reference evidence

This local draft accompanies Section 6.17 and Figure 18. The figure uses saved geometry and outcome records. It requires zero new model steps, solver calls or physical replay.

| Wave | Evidence | Git | Independent Release |
|---|---|---|---:|
| V2805 | Four fixed geometry designs and one admitted route | `1cdd49683` | 471651118 |
| V2806 | Measured static reset and full reference prediction | `727b86eeb` | 471652898 |
| V2807 | Static physical reference and summary | `5997ef1d3`, `68ca760c6` | 471654263, 471654675 |
| V2808 | Both phases on the full 0–96 s geometry grid | `ba3d80cbe` | 471655219 |
| V2809 | Dynamic natural reset and brake prediction ledger | `84e7d3604` | 471656927 |
| V2810 | Both audited 2,200-step stationary histories | `fe05000bb` | 471658671 |
| V2811 | Original 22 s record with one technical censor and one unused slot | `5956dfb5c` | 471659744 for the positive original |
| V2812 | Saved positive audit and original unused negative execution | `a75ed30c2`, `c0be35ca8`, `8bfac9d7e` | 471661659, 471662617, 471662943 |
| V2813 | Two common-delay physical references and local summary | `94393352a`, `d33bf740e`, `c9ec8fcf0` | 471664629, 471666424, 471666880 for the summary archive |
| V2814 | Four-method static comparison and summary | `2075619a3e`, `cae618c5d3`, `1e1ccd47db`, `1c7e002505`, `018abe9bb8` | 471723783, 471724751, 471725385, 471726313, 471726937 |
| V2817 | Matched five-step and full-brake certificates at the two V2813 refusal roots | `93e64ee327` | 471745204 |
| V2819 | Bounded positive-phase physical continuation and summary | `22ed50eb9`, `e52247091` | 471752899, 471753330 |
| V2821 | Original stopped-root screen entry dispositions | `d0ced8732`, `da3cd0a64` | 471759792, 471760258 |
| V2822 | Two stopped-root native proposal screens and summary | `d0fb448cb0`, `ca2d096a14`, `ffe2c35b51` | 471762707, 471763413, 471764054 |

V2813's per-phase releases have independent readback receipts. Recovery of the summary Release uploaded its original separate index and read back the 54,813-byte archive and index. All 40 archive members and their Git blobs matched at the original summary tag. The user-stop marker records the dispatcher stop after both reference phases.

The geometry curves use `runs/v2808_staggered_actor_geometry/drive/RESULT.json`. The measured endpoints and full-state replay counts come from the V2807, V2812 and V2813 `SUMMARY/drive/RESULT.json` files. The rendering code checks classification, full 2,200-step braking, zero replay error, zero bad contacts and the 0.15 m physical floor. [Figure generator](../../../experiments/v2815_staggered_reference_paper_readout/plot.py)

The 22 s and 68 s experiments each preserve a two-phase reference denominator. The table uses V2812's recovered 22 s results and retains V2811's original classifications separately. These are phase-specific reference tests of the same route. Method ranking and any effect of a change in delay across independently sampled layouts remain open.

For the V2813 refusals, the archived `REFERENCE_CERTIFICATES.jsonl` and `RECONSTRUCTED_CERTIFICATES.jsonl` match byte for byte in each phase. Read the last rejected motion certificate immediately before the terminal row. The positive-phase actor braking lower bound is 0.243175467 m at step 8,320. The negative-phase bound is 0.241597079 m at step 8,290. The previous motion certificate was admitted in each phase, and each retained brake ran all 2,200 steps. This readout used saved records and added zero model steps.

V2817 freezes the V2816 root evidence, requires an exact reconstruction of the original axis-cell proofs and varies only the forecast intersection for each request. Each matched prediction pair has identical vehicle pose and control profiles. A separate Python predictor reproduces the production profiles to within `6.94e-17`. The coverage check compares the analytic actor position to the recorded pose over the physical overlap, then evaluates the frozen actor model through the full certificate horizon. [V2817 protocol](../../../experiments/v2817_staggered_same_input_brake/PROTOCOL.md)

V2819 reproduced all 313 preceding certificate rows, along with the full state, controls, lidar and contact history through step 8,320. The first changed proof matched V2817. The measured continuation advanced 65 further steps, then completed 2,200 braking steps after a refusal. The terminal distance was 6.259784 m and the minimum measured clearance was 0.415339 m. The independent audit reconstructed all 2,118 lidar packets. Figure 19 uses the archived online certificate records and verifies their byte-for-byte independent reconstruction, all thirteen admissions and the subsequent refusal. The outcome is one supplementary safety refusal with zero formal assignments. [V2819 protocol](../../../experiments/v2819_staggered_periodic_reference_continuation/PROTOCOL.md) · [Figure 19 generator](../../../experiments/v2820_staggered_continuation_paper/plot.py)

V2821's positive phase was technically censored at entry before any native call, and the negative phase remained unexecuted. V2822 reused the original unused query allowances in the same window. The original V2813 endpoints at steps 10,520 and 10,490 each supplied the measured vehicle root, noisy lidar and shared public grid. The ten slots are saved-root screenings. Each reported a safety refusal with zero actor coverage gap, and no candidate was executed. [V2822 protocol](../../../experiments/v2822_staggered_native_screen_entry_recovery/PROTOCOL.md)

V2823 verifies the saved actor's analytic motion against every recorded actor position in each V2813 tape. For each phase it evaluates the exact horizontal actor interval over the next 22 s and over the full sweep. A 4,097-point spatial grid supplies an upper bound on the minimum circle-to-rectangle distance. The half-spacing Lipschitz allowance supplies the lower bound. The body pose stays fixed throughout this evaluator-only check. [V2823 protocol](../../../experiments/v2823_staggered_frozen_pose_clearance/PROTOCOL.md)

V2814's static summary contains four executed development slots on the same north layout. The source freeze at Git `0766e3ff5` binds 712 entries, including the common public grid and the two remote preclaim failures. The four method archives and summary have independent readback receipts. [V2814 protocol](../../../experiments/v2814_staggered_static_four_methods/PROTOCOL.md)

## V2834 saved-root terminal screen

V2834 ran the previously unexecuted saved-root prediction after Git and Release readback recovered. The V2829 and V2833 windows remain sealed as unexecuted. The RPP root at native step 9,560 passed the standalone brake with a 0.308081 m static lower bound. Four reverse arcs were admitted, but none of the twelve arcs met the predicted strict pose gate. No arc was selected. The independent Release contains 26 verified members and records zero vehicle steps, native queries, physical replay steps and formal assignments. [V2834 Release](https://github.com/frank8763/phase-/releases/tag/phase-v2834-staggered-terminal-readback-screen-readout-20261206)


## Four-method dynamic comparison and matched RP-CCR ablation

Use the ten original V2824 assignments. Preserve the V2824 original records and dispositions, the V2825 audit of the positive RP-CCR tape and the V2826 continued dispositions in the derived ledger.

| Record | Git | Independent Release |
|---|---|---:|
| V2824 original ledger | `a163c0484` | [471774272](https://github.com/frank8763/phase-/releases/tag/phase-v2824-north-offset-dynamic-pair-summary-20261206) |
| V2824 positive RP-CCR tape | `935a72eff` | [471773476](https://github.com/frank8763/phase-/releases/tag/phase-v2824-north-offset-dynamic-pair-positive-rp-ccr-20261206) |
| V2825 saved-tape audit | `6559e0d55` | [471776064](https://github.com/frank8763/phase-/releases/tag/phase-v2825-staggered-positive-audit-recovery-audit-20261206) |
| V2826 continued ledger | `756120948` | [471790367](https://github.com/frank8763/phase-/releases/tag/phase-v2826-staggered-dynamic-unused-slots-summary-20261206) |
| V2826 negative-dwa | `e85c4b30a` | [471786778](https://github.com/frank8763/phase-/releases/tag/phase-v2826-staggered-dynamic-unused-slots-negative-dwa-20261206) |
| V2826 negative-mppi | `60798ba3d` | [471789817](https://github.com/frank8763/phase-/releases/tag/phase-v2826-staggered-dynamic-unused-slots-negative-mppi-20261206) |
| V2826 negative-rp-ccr | `1dc717b3c` | [471779257](https://github.com/frank8763/phase-/releases/tag/phase-v2826-staggered-dynamic-unused-slots-negative-rp-ccr-20261206) |
| V2826 negative-rp-ccr-axis | `3d3cb98f8` | [471782445](https://github.com/frank8763/phase-/releases/tag/phase-v2826-staggered-dynamic-unused-slots-negative-rp-ccr-axis-20261206) |
| V2826 negative-rpp | `f9bd36e83` | [471784648](https://github.com/frank8763/phase-/releases/tag/phase-v2826-staggered-dynamic-unused-slots-negative-rpp-20261206) |
| V2826 positive-dwa | `8ff0efa85` | [471785712](https://github.com/frank8763/phase-/releases/tag/phase-v2826-staggered-dynamic-unused-slots-positive-dwa-20261206) |
| V2826 positive-mppi | `35fd7d4c3` | [471788035](https://github.com/frank8763/phase-/releases/tag/phase-v2826-staggered-dynamic-unused-slots-positive-mppi-20261206) |
| V2826 positive-rp-ccr-axis | `3f30c50b6` | [471780432](https://github.com/frank8763/phase-/releases/tag/phase-v2826-staggered-dynamic-unused-slots-positive-rp-ccr-axis-20261206) |
| V2826 positive-rpp | `c6f2b69b9` | [471783637](https://github.com/frank8763/phase-/releases/tag/phase-v2826-staggered-dynamic-unused-slots-positive-rpp-20261206) |

Run the bound readout on Phase CPU6 using the saved archives. It compares exact state, control, contact and lidar prefixes and measures clearance only at identical candidate inputs. [Protocol and figure generator](../../../experiments/v2827_staggered_dynamic_readout/PROTOCOL.md)

## Static terminal screen and comparison table

The original V2828 claim report used the phrase “four baseline slots” for the negative dynamic phase. The four-system result contains RP-CCR and three baseline slots. The axis-only RP-CCR slot belongs to the forecast ablation. The checked V2827 ledger supplies both denominators.

Section 6.18 takes each layout's two-phase results from the six ledgers linked in the table. The readout records each source Git commit, Release locator and ledger digest.

## Reconstructing the six-layout outcome table from archived bytes

The readout downloaded the six source Release archives and the V2835 manuscript archive. For each it verified the index, archive blocks and member hashes against the saved receipt. The required ledger bytes also matched the corresponding Git blobs. It reconstructed all 60 method assignments directly from those six downloaded ledgers and reproduced the archived V2830 rows, including each layout's strict-arrival phase labels, all five disposition counts and every paired RP-CCR forecast difference.

The reconstruction reads saved evidence and uses no vehicle integration, native query or physical replay. To repeat the archive check, use the [archive verifier](../../../experiments/v2725_north_reproduction_package/verify_archive.py) with each source receipt, ROUND.INDEX.json and ROUND.tar.gz. The [reconstruction record](../../../runs/v2836_paper_archive_reconstruction/drive/RESULT.json) lists each source commit, Release and checked ledger digest. The finished [paper evidence snapshot](https://github.com/frank8763/phase-/releases/tag/phase-v2835-paper-evidence-readout-20261207) is a separate archive.

The standalone reconstruction package accepts the six original Release downloads and rebuilds the tables using the Python standard library. The clean-directory check reproduced all layout rows and method totals and refused a modified index. [Download layout and reproduction command](../../../experiments/v2838_dynamic_table_reproduction/README.md)
