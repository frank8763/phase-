# V2850 preparation gate review

V2851 checked the registered inputs without running any controller. V2850
remains a frozen preparation registration, not a completed confirmation study.
All 96 method assignments remain **unexecuted**. Geometry failures are not
controller safety refusals, bounded nonarrivals or technical censors.

## Continuous geometry findings

| Layout | Actor/static minimum surface gap (m) | Preparation finding |
|---|---:|---|
| C01 | 0.470000 | No overlap in this necessary check |
| C02 | 0.490000 | No overlap in this necessary check |
| C03 | 0.250000 | Nominal P2 goal footprint overlaps an existing static object |
| C04 | 0.290000 | Nominal P1 goal footprint clearance is below 0.15 m |
| C05 | -0.030000 | Actor sweep overlaps rectangle 1; reject this registered geometry |
| C06 | 0.134094 | Below the prior actor/static 0.15 m screen; P2 start also requires coordinate-contract resolution |

The sweep covers the entire registered sinusoidal period. An analytic segment
distance calculation and 10,001 equally spaced positions bracketed each result
within half the sample spacing. The C05 witness is actor center (0.10, -2.68),
radius 0.10 m, against rectangle 1 centered at (0.25, -3.75), half extents
(0.08, 1.15). Center-to-rectangle distance is 0.07 m, giving -0.03 m surface
clearance. This is an input geometry defect, not a measured vehicle collision.

Nominal endpoint checks use the existing 0.44 by 0.375 m half-extent envelope.
Under the historical body-center convention, C03 P2 goal clearance is
-0.009000 m, C04 P1 goal clearance is 0.107378 m and C06 P2 start clearance
is 0.091000 m. The arrival-region feasibility of the two goals is still unknown;
an unsafe nominal center does not prove that every pose in its 0.45 m region is
unsafe. V2850 must explicitly bind body-center versus root coordinates before
vehicle entry. Neither interpretation repairs C05's actor/static overlap.

All six sweeps enter the historical central protected square [-0.8,0.8]^2.
This is a diagnostic against the earlier junction convention. V2850 has not
yet frozen the junction-preservation region, so no new geometric gate is
silently introduced. That contract must be resolved before physical work.

## Source and comparison gates

Twenty of the 21 candidate source entries match their historical source
witness. The DWA configuration entry points at the wrong directory:
`experiments/v2294_aligned_curvature/DWA_CONFIG.json` is absent. Its actual
consumer reads `runs/v2294_aligned_curvature/DWA_CONFIG.json`, whose bytes match
the V2824 source witness. This locates a metadata correction for the next
freeze; it does not modify the original registration or qualify the transitive
runtime dependency closure. G1 and G2 remain pending.

The 24 task identities, 96 assignments and cyclic method order are internally
consistent. The phrase "same causal sensor stream" still needs an executable
contract: identical sensor/noise laws and matched initial states are possible;
different vehicle trajectories do not produce identical measured values.
Action, native work, stop, decision and timing budgets need source-bound
enforcement before any four-method comparison starts.

## Statistical scope

Only C04–C06 are held out: three independent layout clusters, not twelve
independent confirmation observations. For an exact paired layout sign-flip
comparison there are 2^3 = 8 sign assignments. Even with every nonzero layout
difference favoring RP-CCR, the smallest attainable one-sided p value is 1/8
and two-sided p value is 2/8. Multiple comparisons do not improve this limit.
This design can describe observed differences but cannot substantiate a
conventional p<0.05 superiority claim using that test.

The existing six-layout development evidence remains 5/12 strict arrivals for
RP-CCR, 3/12 for axis-only RP-CCR and RPP, and 0/12 for DWA and MPPI. Its four
equal-input braking contrasts remain mechanism evidence. No new superiority,
generalization, equal-compute or real-time claim is added by this gate review.

## Executable next sequence

1. Preserve V2850's full 96-slot unexecuted ledger and every frozen input.
2. Define a separately versioned, finite preparation protocol to resolve map,
   actor/junction, endpoint coordinate and arrival-region validity **before**
   any method outcome is available. Retain all geometry rejections; do not
   quietly replace a rejected member of V2850.
3. Set the confirmatory layout count and multiplicity rule by an explicit
   minimum meaningful effect and prospective power/sensitivity analysis.
   Do not inflate sample size using phase rows or exact repeats. A larger
   independent layout set improves resolution but does not guarantee power.
4. Freeze actual method entries, configuration and complete dependencies on
   CPU5. Verify common sensor/action/capture/stop/replay contracts on public
   development fixtures on CPU2 under isolation and both locks.
5. CPU4 performs geometry while CPU6 prepares the blinded analysis. After all
   gates pass, dispatch finite CPU2 batches once, then close each batch's
   replay, independent audit, Git and Release before the next batch.

V2850's earlier 3.5–6 day estimate was conditional on a valid design and healthy
qualification chain. It is not a completion countdown while these gates fail.
Re-estimate after the corrected finite design and CPU2 qualification timings
are available. Paper prose and the already sealed result tables can continue
in parallel on CPU6.

Sources: `runs/v2851_confirmation_preparation_audit/GEOMETRY.json`,
`PREPARATION_AUDIT.json`, `BLIND_LEDGER.json`, `INPUT_FREEZE.json`, and
`PRIOR_REMOTE_READBACK.json`. These are preparation records with zero new
vehicle steps, native proposals, physical replay or formal executions.
