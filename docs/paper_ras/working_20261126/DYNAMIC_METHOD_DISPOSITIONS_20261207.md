# Dispositions by method in the six dynamic development layouts

This table supplements §6.18 of the RAS working manuscript. Each method has twelve registered assignments across six layouts and two actor phases per layout. The stationary prefix and complete brake were each 2,200 native steps. The shared motion bank had a 2,100-step maximum commitment. The two phases are paired within each layout.

| Method | Registered | Strict stopped arrival | Safety refusal | Bounded nonarrival | Technical censor | Unexecuted |
|---|---:|---:|---:|---:|---:|---:|
| RP-CCR | 12 | 5 | 7 | 0 | 0 | 0 |
| Axis-only RP-CCR | 12 | 3 | 9 | 0 | 0 | 0 |
| RPP | 12 | 3 | 7 | 2 | 0 | 0 |
| DWA | 12 | 0 | 9 | 3 | 0 | 0 |
| MPPI | 12 | 0 | 5 | 7 | 0 | 0 |
| Total | 60 | 11 | 37 | 12 | 0 | 0 |

Full RP-CCR reached the strict stopped goal in five phases. It added one strict arrival over axis-only RP-CCR in each of two pairs, with ten ties. The affected pairs were the east phase of North, shifted west, and the negative phase of North, offset. RPP also arrived in the affected North, offset phase. These development results support a descriptive difference under the registered conditions. Ranking on unseen layouts and realized computing performance remain open.

The ten-slot North, staggered row follows the reconciled V2827 ledger. Its source inventory retains the original V2824 technical censor and nine unexecuted slots alongside the V2825 audit and V2826 execution of those nine slots. The V2829 terminal diagnostic concerns a saved static root and adds zero assignments to this table.

Each source ledger was checked against its Git digest in an independent Release readback receipt. The aggregate counts also match the archived V2830 readout. [V2830 manuscript and evidence](https://github.com/frank8763/phase-/releases/tag/phase-v2830-dynamic-comparison-paper-paper-20261206)

The phase matrix shows the original phase labels beside all five method dispositions. Each pair of rows uses the same layout. [Vector PDF](figures/dynamic_matched_phase_dispositions.pdf) · [Figure generator](figures/plot_dynamic_phase_dispositions.py)

| Layout | Source Git | Independent Release |
|---|---|---|
| North, shifted west | `d7fd36503e` | [Ledger archive](https://github.com/frank8763/phase-/releases/tag/phase-v2723-north-commitment-continuation-paper-readout-20261206) |
| East | `e97a109187` | [Ledger archive](https://github.com/frank8763/phase-/releases/tag/phase-v2734-east-dynamic-paired-transfer-summary-20261206) |
| South | `91e9cebeb9` | [Ledger archive](https://github.com/frank8763/phase-/releases/tag/phase-v2746-south-dynamic-paired-transfer-summary-20261206) |
| West | `fe55728aca` | [Ledger archive](https://github.com/frank8763/phase-/releases/tag/phase-v2747-west-dynamic-paired-transfer-summary-20261206) |
| North, offset | `6216d69509` | [Ledger archive](https://github.com/frank8763/phase-/releases/tag/phase-v2748-north-offset-dynamic-paired-transfer-summary-20261206) |
| North, staggered | `f794339a47` | [Ledger archive](https://github.com/frank8763/phase-/releases/tag/phase-v2827-staggered-dynamic-readout-20261206) |
