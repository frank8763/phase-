# PSF/PCBF selected nominal source comparison

One CPU0/nice19/thread1 stdlib AST/byte readout <=120s. Read exactly eight
files each from selected V2151 PSF and V2141 PCBF source directories: nominal,
current_request, request, geometry, kinematics, filter, navigation and context.
No historical imports, transforms, functions, controller/NLP/model, Source,
plant, replay or audit. Record actual file SHA and nominal function AST/lines.
Report byte equality of the selected nominal and request/geometry/kinematics,
and exact single-line request/filter differences, preserving them rather than
normalizing away differences. Record different navigation scopes explicitly.

This is selected local source equivalence, not a complete runtime/dependency
binding, equal realized nominal values, equal route/cadence/work, native-author
algorithm equivalence or a nominal-only physical contrast. Do not execute the
nominal function to manufacture a paired fixture. Preserve old methods/results.
No claim that shared nominal source solves the outstanding fairness problem.

Output<=8KiB in existing S2152,32KiB precharge under joint2MiB. One attempt;
retain first error, no report-format retry. No new runroot/credit/qualification.
All120/20/new8 unchanged; physical source/capture/2200/200/Nplus1/replay/audit
requirements remain unqualified. New files LOCAL after d6dae/sealed V2185.
