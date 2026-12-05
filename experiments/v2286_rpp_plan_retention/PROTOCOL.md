# RPP unchanged-plan retention

V2285 applied no further commands after its first reverse request at
native tick 3,765. That route is explicitly forward. The recorded rear
axle was closest to route arclength 3.55998 m. The bridge reinstalled the
entire route at every dispatch, although the registered nearest-point
search is limited to 3 m starting from the internal path head.

Prepare one candidate that calls Nav2 setPlan only on a new path, allowing
Nav2's path handler to retain normal progress. The unchanged registered
RPP settings, original native C ABI inputs, forward-only command gate,
measured-ray costmap and V2285 brake supervisor all remain in force.
Test both C ABIs on the same failing tick. To match the true restart
history, process each real accepted input since the last supervisor
reconstruction followed by the same saved failure input. Only the old
bridge needs to reproduce the original recorded commands. Require old
reverse and new in-domain forward or reject the candidate.

After source readback and the zero-step entry, allow at most one drive on
the same task. Use CPU2 and both Phase locks with the existing isolated
runner, one numerical thread, nice 19, and a 1,500-second wall cap. Use
CPU4 briefly for compilation and CPU5 briefly for transport. Preserve the
24000-step normal cap, original 2200-step terminal stop, audit and exact
replay. Neither the recorded V2285 failure nor an immediate success at the
failure frame changes the formal denominators. Stop, settle and audit
this diagnostic without further policy variants.
