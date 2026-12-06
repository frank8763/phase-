# Quantify same-input forecast bounds in the supplemental ablations

Use V2749's verified pairs from south, west and north offset. Bind its
candidate logs, native proposal logs, recorded full states, controls,
contacts and lidar. Compare only the shared recorded prefix and the
candidates whose route index, observation identity, native profile,
request hash, predicted poses, controls, legality and static bound
agree. Record requests evaluated in only one arm separately.

Count matched candidate pairs with tighter or equal full-history
actor clearance bounds and separate changes that cross the original
0.24353421020226934 m admission gate. Report the number and native
location of verified changes, their bounds and the largest measured
increase or decrease. Keep a change to the bound distinct from a
different executed action and a strict stopped arrival difference.
Each layout and phase remains visible, including unavailable
ablation pairs. This is a descriptive audit of the examined candidate
pool. It adds no solver calls, scores on new requests or vehicle steps.

Wait for V2749 and the V2750 manuscript archival process to release
their resources. Require V2749's actual Git and independent Release
readback. Use CPU4 for the bounded 180-second archival computation
and CPU5 for transport within a 129,000-second overall limit.
