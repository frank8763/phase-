# What the onward ablation can identify

The current no_onward intervention removes a continuation search and replaces
the composed-route feedback check with a standalone-prefix feedback check. It
also changes computation before execution. It is therefore a system intervention
on continuation checking and its cost. It is not a pure candidate-eligibility
contrast with an established shared feasibility table.

V2207 verifies five unchanged source/result SHA values and extracts four exact
function AST/line witnesses. No historical function or transform was executed.
The witness result is
`runs/v2152_weekend_research_program/ONWARD_CONTRAST_SEMANTICS.json`; the bounded
protocol and readout are in `experiments/v2207_onward_contrast_semantics/`.

| Stage | Full source | no_onward source |
|---|---|---|
| Fallback candidates | Nominal and shadow prefix proofs; sorted candidate list, first eight | Same retained generation source |
| Per-candidate continuation | Search from predicted prefix endpoint with carried memory and time offset | Omitted before execution |
| Composition | Re-simulate prefix plus onward rows; assert state/control/memory agreement<=1e-8; assert complete proof | Prefix retained as its own proposal |
| Feedback admission | Original task goal and composed proposal | Copy of input whose terminal goal is the prefix endpoint; standalone prefix proposal |
| After physical prefix | Measured continuation remains required | Measured continuation remains required; prefix is explicitly not whole arrival |
| Runtime stopping | Deadline breaks and first selected candidate | Deadline breaks and first selected candidate, with different intervening work |

Exact original witnesses are `current_goal_source.py:57` through its selected
return: onward search at60, composition at65, assertions at69/71 and composed
feedback at73. The ablation string in `transforms.py:38` sets prefix goal at43,
calls its feedback check at44, and marks measured continuation still required
at55. These numbers are tied to the file hashes in the result, rather than an
assumption that the files always retain these line numbers.

Let P_i denote the standalone-prefix feedback predicate used by the ablation.
Let S_i denote the full arm's onward-search result and C_i its composed-route
feedback predicate, conditional on its composition/proof assertions returning.
The full source accepts the first actually reached candidate with S_i and C_i;
the ablation accepts the first actually reached candidate with P_i. Failed
composition/proof assertions terminate that invocation instead of recording a
simple false predicate and continuing. Deadline-limited visited sets may differ.
Consequently the source inspection supplies neither C_i=P_i nor an acceptance
set inclusion. A composed admission is not a measured standalone-prefix
counterfactual. An onward-search failure does not reveal P_i.

The V2182 ideal `onward_selection` helper instead selects the first supplied
pair of true prefix/onward flags. Its synthetic positives remain valid tests
of that supplied table. They do not establish that a real execution supplies
all those flags or that its onward flag includes the real composed admission,
composition failures and deadline behavior. The separate observational
`Facts.summary` correctly labels composed feedback as distinct from prefix
counterfactuals; unperformed tests remain unknown. No old helper is altered or
requalified by this analysis.

This narrows the useful breakthrough target. To claim avoidance of a dead end
and a viable alternative, a future qualified development pair needs a common
candidate identity, an observed admission/selection divergence, a complete
measured handoff record and a complete audited alternative outcome. Candidate
identity must bind the actual prefix rows/origin/memory/time offset, rather
than matching refuge ordinal alone. Do not fill an untested prefix predicate
from a composed proof or run an extra hidden search to complete a table.
Whole-task arrival remains the primary endpoint. Avoided physical motion can
be a secondary resource endpoint only with the added continuation work and
all model/controller costs accounted for; q1159 subsets cannot establish total
work savings. Unknown internal work stays unknown.

The existing WE01 pair supplies admission divergence with incomplete outcome
evidence; WE02 selects the same refuge and neither arm completes; WE04 selects
the same refuge and both complete. None closes the proposed benefit chain.
The original20 assignments, eight paired tasks, four unpaired controls and the
locked new8 assignments are unchanged. No phase is replaced and no safety or
evidence threshold is reduced. A future pure selection-table diagnostic would
be a separately identified module question, with every necessary evaluation
declared and charged; it cannot silently replace this original system ablation.

This work performs static source interpretation only: zero original modules,
models, optimizers, Source, plant, replay or new physical audit. Complete
recording/source/2200tail/200error-stop/Nplus1/replay/independent qualification
still blocks new physical work. Metadata stays within the existing joint2MiB
cap and no new capacity credit or runtime authority is claimed. All new
materials are LOCAL after d6dae/sealed V2185, requiring future exact Release
member hashes. Closed qualification and recording branches remain closed.
