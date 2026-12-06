# Shared departure from the existing archived delay grid

V2525 halted before computation because it compared decimal binary floats
for equality. Its failure archive remains closed. Consume the existing
verified V2515 grid instead of rerunning the V2525 screen. At each integer
delay, bound the allowed ±0.5 s actor clock perturbation by the original
maximum actor speed, with half a sample for the stationary hold. Select
the largest worst-case bound across both phases with earlier time for ties.
Independently recompute only the selected delay on the real saved poses,
including start, motion and full 2,200-step tail. Preserve both phases
and the unedited evidence. Use upward numerical rounding of the speed.

This supports an actual common-departure experiment. It grants no dynamic
navigation claim. Zero physical steps, CPU4 geometry and CPU5 verified
Git and Release transport, 600-second wall cap. No Stage or hardware.
