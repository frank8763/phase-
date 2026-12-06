# Measured west-phase transfer limits in the vertical corridor

The registered west pair compares two commitment lengths at the same measured departure state, native step 6,915. Both used identical modeled-reference requests, identical causal measurement history and the same complete brake and prediction acceptance floor. The trajectories, actuator controls, range packets and contacts agree through native step 8,130, including 1,215 steps after the common departure.

| West arm | Physically recorded and replayed steps | Motion after the shared departure | Final goal distance (m) | Minimum physical clearance (m) | Outcome |
| --- | ---: | ---: | ---: | ---: | --- |
| Five-step, V2575 | 10,330 | 1,215 | 5.352091 | 0.297666 | Safety refusal |
| Selected partition with 2,100-step maximum, V2575 | 10,355 | 1,240 | 5.328470 | 0.297666 | Safety refusal |
| Selected partition with 3,400-step maximum, V2576 follow-up | 12,515 | 3,400 | 3.612397 | 0.200811 | Safety refusal |

All three traces completed the 2,200-step brake and passed exact replay and independent physical and causal audits, with zero bad contacts and zero actor-coverage gaps. The five-step arm's next motion-and-brake prediction fell to 0.243267 m at the decision after step 8,130. The first longer arm then refused a fresh brake at step 8,155, with predicted actor clearance 0.223660 m against the shared 0.243534 m prediction floor.

The follow-up tested the previously modeled wider partition after the first longer arm's refusal. At the step 10,315 transfer, the actor component of a new brake had a 0.693815 m lower bound. The static component fell to 0.205019 m, versus 0.278474 m at the modeled state. The measured position differed from the modeled position by 0.067150 m. The retained certificate still authorized the complete brake. Its independently verified route reached a minimum measured clearance of 0.200811 m, above the 0.15 m physical floor. The follow-up stayed within the original actor and physical contracts.

The observed west contrast supports a phase-specific difference in safe progress before refusal. The east case has a supplemental strict-arrival witness with the original technical censor preserved. The development comparisons add zero formal tasks. [East paired evidence](./PHASE_VERTICAL_COMMITMENT_PAIR_20261206.md)

Remote sources are the [registered west pair](https://github.com/frank8763/phase-/releases/tag/phase-v2575-vertical-west-refuge-commitment-pair-summary-20261206) and the [wider follow-up](https://github.com/frank8763/phase-/releases/tag/phase-v2576-vertical-west-wider-commitment-summary-20261206).
