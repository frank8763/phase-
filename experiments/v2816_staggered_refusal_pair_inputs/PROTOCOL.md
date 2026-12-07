# Bind the two archived V2813 refusal roots

Prepare two saved inputs from the 68-second reference runs for a
later matched RP-CCR forecast comparison. Use exactly the positive
first motion refusal at native tick 8,320 and the negative first
motion refusal at tick 8,290. Both references belong to one north
staggered-opening layout.

On CPU5, read back the independent Release indexes and verify their
recorded hashes. On CPU6, verify the required local bytes against
those indexes, the byte-exact certificate reconstruction, the
measured root and noisy lidar timestamp, and the complete retained
2,200-step brake. Bind the causal observation prefix from native
tick zero through the decision tick. Hash full-state evidence
separately from the noisy observations available at the root.

The intended follow-up compares axis cells with the periodic-history
intersection using the same original five-step request, measured
root, public setup, causal input and complete 2,200-step prediction
for each of the two roots. Retain the 0.24353421020226934 m
prediction floor and the 0.15 m physical floor. The paired prediction
requires its own bounded CPU2 dispatch with both locks, isolation,
and independent verification. The fixture preparation performs zero
model integrations, solver calls, policy predictions, replays or
new assignments. It preserves the original safety refusals.
