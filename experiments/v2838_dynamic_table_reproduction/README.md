# Reproduce the six-layout dynamic outcome table

This supplement rebuilds the Section 6.18 layout rows and the companion method totals from the six original development ledgers. The program requires Python 3.10 or newer and the standard library.

Keep the package's directory hierarchy. Download ROUND.INDEX.json and ROUND.tar.gz from each linked Release into a directory named for that Release ID under a shared downloads folder.

| Layout | Downloads directory | Source |
|---|---|---|
| North, shifted west | 471353048 | [Release](https://github.com/frank8763/phase-/releases/tag/phase-v2723-north-commitment-continuation-paper-readout-20261206) |
| East | 471396910 | [Release](https://github.com/frank8763/phase-/releases/tag/phase-v2734-east-dynamic-paired-transfer-summary-20261206) |
| South | 471442668 | [Release](https://github.com/frank8763/phase-/releases/tag/phase-v2746-south-dynamic-paired-transfer-summary-20261206) |
| West | 471462717 | [Release](https://github.com/frank8763/phase-/releases/tag/phase-v2747-west-dynamic-paired-transfer-summary-20261206) |
| North, offset | 471478717 | [Release](https://github.com/frank8763/phase-/releases/tag/phase-v2748-north-offset-dynamic-paired-transfer-summary-20261206) |
| North, staggered | 471791379 | [Release](https://github.com/frank8763/phase-/releases/tag/phase-v2827-staggered-dynamic-readout-20261206) |

Run this command from the package root.

~~~sh
python3 experiments/v2838_dynamic_table_reproduction/rebuild.py downloads --markdown
~~~

Run the same command without the markdown flag to get the per-layout dispositions, strict arrival phase lists, paired RP-CCR differences and method totals as JSON. The program checks the saved Git receipt, index digest, archive length and blocks, all member hashes and the twelve registered phases for every method.

This procedure reproduces the result accounting from saved ledgers. A new simulation requires the original Phase runtime, vehicle tapes, controller interfaces and experiment protocols.
