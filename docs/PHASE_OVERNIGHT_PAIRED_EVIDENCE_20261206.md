# Phase overnight paired evidence · 2026-12-06

## Static full courses

The two static courses each span approximately 8 m from start to goal. The four candidates shared the public route, the command domain and predictive stopping gate. The reference demonstrated physical feasibility in both directions. On the east-to-west route its already executed conservative footprint came within 0.157 m of an obstacle, below the candidates' predictive gate. The measured outcome supports a direction-specific bottleneck under the common supervisor.

| Method | West to east | East to west |
| --- | --- | --- |
| RP-CCR-GUIDED | 到达 | 安全拒绝 |
| RPP | 到达 | 安全拒绝 |
| DWA | 到达 | 安全拒绝 |
| MPPI | 安全拒绝 | 安全拒绝 |

The eight candidates produced three arrivals and five safety refusals. Ten runs including references provided 126,360 recorded and exactly replayed steps. [Full static results](V2330_STATIC_TERMINAL_ALIGNMENT_20261206.md)

## Dynamic RP-CCR component ablation

On the 2.8 m B development course, the short-only and long-enabled controllers independently reset to the same complete initial state and observed the same first sensor frame. Their controls, physical states, contacts and observations agreed for 3,480 steps. A causal stop-and-observe trigger then admitted 2,100 forward steps and a complete 2,200-step brake. The long arm ended 0.397 m from the goal and the short arm 2.033 m away. The recorded long arm met the position, heading and speed endpoint, and supplemental reconstruction verified all causal decisions and execution. The original long arm remains technically censored in the run ledger because its first causal audit failed. [Verified supplemental audit](https://github.com/frank8763/phase-/releases/tag/phase-v2372-b-exact-allocator-audit-20261206)

![Actual goal distance and physical clearance for the two prospective arms](figures/v2374_prospective_b_pair.png)

The two A entrance conditions had arriving references and no admitted long action. Their four causal candidate runs were safety refusals. [A comparison records](PHASE_A_VISIBLE_START_COMPARISON_20261206.md)

| B phase perturbation | Reference | Short only | Long enabled | Exact paired audit |
| --- | --- | --- | --- | --- |
| −4 s | arrival | technical_censor | unexecuted | Unavailable |
| +4 s | unexecuted | unexecuted | unexecuted | Unavailable |

Use the B outcomes as evidence about an intervention within B's fixed geometry and the tested observation conditions. Report the A safety refusals alongside them. These experiments leave the original formal sample counts unchanged and do not establish overall superiority of RP-CCR on an independent task population.
