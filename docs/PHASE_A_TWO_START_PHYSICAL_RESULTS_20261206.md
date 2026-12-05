# Active observation across two A development starts

Each row uses the same full reset and measured first packet within its start. The two policies use the same causal forecast, decision schedule and complete braking rule within that start. The sampled commitment schedule was selected using saved measurements. The starts use the same declared actor realization and sensing seed.

| Start | Initial observation | Measured endpoint classification | Physical steps | Terminal distance (m) | Minimum measured clearance (m) | Original status |
| --- | --- | --- | ---: | ---: | ---: | --- |
| First | stationary | safety refusal | 5,700 | 2.537 | 0.270 | safety refusal |
| First | active | arrival | 9,600 | 0.322 | 0.270 | arrival |
| Second | stationary | safety refusal | 5,200 | 2.801 | 0.395 | technical censor |
| Second | active | arrival | 8,600 | 0.071 | 0.326 | technical censor |

Every recorded trajectory included full 2,200-step braking, exact replay and independent physical and causal checks. The second-start supplementary prefix comparator originally included recorder wall-clock timestamps. The original technical classifications remain in the run ledger. The supplemental audit recovers its measured endpoints by verifying simulation time and all command inputs, states, controls, contacts and lidar over the full archived prefix. Development evidence and formal comparison counts remain separate.
