# Reproducing the supplemental dynamic comparisons

The south, west and north offset layout results each contain two actor phases and ten registered slots. Within a phase each method reproduces the same 2,200-step stationary tape and noisy lidar history. The plant timestep is 0.01 s. The dynamic obstacle has radius 0.10 m and follows a sinusoid along the registered axis with 1.10 m amplitude and 0.065 rad/s angular frequency. Actor truth is used by simulation and independent audit. The online gate receives the public strip and causal measurements.

| Layout | Phase | Lidar seed | Phase angle (rad) | Actor center anchor (m) | Motion axis |
|---|---|---:|---:|---|---|
| South | Positive | 10060421 | 1.570796327 | (1.55, -1.55) | (1.0, 0.0) |
| South | Negative | 10060421 | 4.712388980 | (1.55, -1.55) | (1.0, 0.0) |
| West | Positive | 10060422 | 1.570796327 | (-1.55, -1.55) | (0.0, 1.0) |
| West | Negative | 10060422 | 4.712388980 | (-1.55, -1.55) | (0.0, 1.0) |
| North offset | Positive | 10060423 | 1.570796327 | (1.55, 1.55) | (1.0, 0.0) |
| North offset | Negative | 10060423 | 4.712388980 | (1.55, 1.55) | (1.0, 0.0) |

| Layout | Frozen source commit | Verified summary |
|---|---|---|
| South | `f8b43cab30f2d8ae39eb6de3529ae74fa373eb33` | [Git and Release ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2746-south-dynamic-paired-transfer-summary-20261206) |
| West | `ee57bdfdf6a699de434b4c557adafbd5d54d7071` | [Git and Release ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2747-west-dynamic-paired-transfer-summary-20261206) |
| North offset | `64fe0a8332c51712498c3ae4a9e8e8b2e475af74` | [Git and Release ledger](https://github.com/frank8763/phase-/releases/tag/phase-v2748-north-offset-dynamic-paired-transfer-summary-20261206) |

Each ledger retains the registry, per-slot results and archive receipts. For a downloaded Release, compare the compressed archive, index and block and member hashes against its recorded closure receipt. Use the standard-library checker in the original reproduction package.

```sh
python3 experiments/v2725_north_reproduction_package/verify_archive.py \
  REMOTE_CLOSURE.json ROUND.INDEX.json ROUND.tar.gz
```

Read `ASSIGNMENTS.json`, `SOURCE_READBACK.json`, `RESULT.json`, `REPLAY.json`, `INDEPENDENT_AUDIT.json` and `TRAJECTORY_AUDIT.json` for each executed scope. Keep the original technical and unexecuted dispositions in all denominators. For a mechanism contrast compare the exact state, actuator, contact and observation prefix, then match the proposal bytes, observation identity and predicted pose and control hashes at the same decision. The prediction floor is 0.24353421020226934 m and the physical floor is 0.15 m. The original 2,200-step brake and strict terminal position, heading and speed checks apply.

A new end-to-end run requires the pinned Phase runtime, model, saved anchors and controller bindings in the source freeze, and the original isolation and resource partition. This supplement records verification of archived bytes and the existing simulated runs. Restoration on an outside host remains untested.

[Phase runtime and migration notes](../../../MIGRATION.md)
