V2282 is the paired long-horizon development cohort. Run outputs are under
runs/v2282_paired_long_horizon. It is separate from V2281 formal accounting.

Run `python -B experiments/v2282_paired_long_horizon/readout.py` to check
completed results against the task registry and compare recorded start poses,
initial sensor packets, actual actor motion and model identity. The readout
also measures how far each vehicle moved during normal control and during the
stop suffix.

The 60-second normal cap at a requested 0.08 m/s yields 4.8 m of nominal
straight-line travel. The nominal time to enter the 0.45 m goal radius is
81.45–94.39 s across these tasks, before allowing for turns and waiting.
Measured physical velocity can exceed the request speed briefly. V2282
measures finite-horizon progress and clearance, and the diagnostic arrival
predicate checks final distance and translation speed. The current RP-CCR
adapter records the live scan hash while the analytical search uses measured
state and the known map. DWA uses the live ranges in its obstacle cost.
