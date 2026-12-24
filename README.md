# RP-CCR • Dynamic passage and the next feasible action

Research artefacts for the non-learning Ackermann planning study. For the
assembled archive, use the snapshot tagged **rpccr-repro-20261224-v1**.
See [availability and rights](NOTICE.md). The licence is pending.

## Check the published numerical claims

Run from this directory under Python 3.10 with NumPy installed, without optimisation.

```sh
python -B recompute.py
python -B report/verify.py
```

The first command checks the paired layout-level analysis and guard sensitivity.
The second checks the original handover analysis, historical controls, continuous
clock series and offline diagnostics. These two commands do not run a vehicle.
