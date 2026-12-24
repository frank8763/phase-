# Release checks

The run files in this directory describe local quality checks of the portable release. They neither extend the experiments nor change the original recorded outcomes.

- [Replay results](replay.json) contain 2,019 records in 38 q3 series and 128 historical Z records. All 2,147 saved command sequences were integrated successfully. The eight arrays matched the recorded digests for every stored trace, covering 31,342,986 logged native steps. A match of a failed or interrupted trajectory means that its stored prefix was reproduced.
- [Replanning examples](solve_examples.json) cover both N arms and selected other configurations. All 11 paused-clock examples matched on eight arrays. The three live-clock examples ran to a decision but produced different time series. The changing cost of planning is part of the live-clock design.
- [Observation examples](observation_examples.json) contain the frame count and the SHA-256 digest of the uncompressed JSON for five pairs of sensor and contact logs. Both physical interruptions are included. Their failing state is appended for the contact check only.

Re-run the commands in the top-level README to check your own platform. Numerical identity is empirical for the environment tested, not a guarantee for other architectures.
