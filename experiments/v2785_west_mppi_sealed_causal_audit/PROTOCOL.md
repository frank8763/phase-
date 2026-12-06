# Audit the sealed west post-wait MPPI tape

V2784 executed the unused V2781 physical continuation. It recorded
11,245 physical steps with exact full-state replay and passed the
independent physical audit. Its separate causal audit failed because
the entry wrapper omitted the analysis interface provided by V2781's
frozen runner. Preserve both censored outcomes and the original
V2774 comparison.

Bind the V2784 archive and use the frozen V2781 runner as the audit
interface on the sealed tape. The original V2719 causal auditor
must reconstruct every decision byte, the complete 7,525-step prefix,
all lidar packets, contact and actuator evidence, prediction coverage,
physical reserves and the complete 2,200-step brake. Write the audit
and recreated decision log only in V2785. Report the observed
terminal event separately from V2784's technical disposition. Add no
new physical step, replay, native proposal or formal assignment.

Use isolated CPU2 and both original locks for one audit up to 600 s.
Use CPU5 for binding and readback, at most 2,400 s overall and before
the original V2781 deadline of 2026-12-07 20:31:53 +0800. Preserve all
original anchors and the first audit outcome.
