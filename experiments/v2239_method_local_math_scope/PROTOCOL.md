# Method-local mathematical cores and one shared nominal

The camera-independent recording driver must not silently reuse PSF's entire
science directory for PCBF. V2151 filter.py and V2141 filter.py differ in the
PCBF auxiliary slack initializer (+.01 versus minimal feasible slack). Their
nominal.py bytes are identical. Preserve both already-closed scientific
versions, PCBF's status8 refusal and PSF's original behavior; no solver rerun,
new initializer, weight change, status override or mathematical candidate.

Implement an actual reusable math-core interface: exact original definitions
and module statements compiled into private namespaces, original import nodes
resolved to method-local geometry/kinematics/oracle rather than process-global
sys.modules aliases. A single exact shared nominal module instance serves
both methods. Fixed solve dispatch retains each registered method/core; future
qualified workers must supply their separately qualified NumPy/minimize and
retain original finite query, readonly peer, input/evidence/response gates.
This module does not construct a worker, import NumPy/SciPy or grant admission.

One CPU0 stdlib <=120s binding/control test: compile original pure mathematical
definitions only, never invoke nominal/controller/geometry/solver functions.
Check the actual function globals/import resolver and AST-identical original
PCBF slack difference, method isolation, shared nominal object identity,
changed/missing method source refusal and decoy global alias noninterference.
No synthetic accepted-solver PASS, original NLP/model/plant/Source/replay/audit.

Precharge48KiB existing S2152/joint<2MiB. One new selected Git push/ref/Release;
all actual remote block/member/whole/index SHA, RAMtransport/noeligiblecleanup,
inputs/anchors kept/newcredit0. Late checkpoint/current/handoff LOCAL. This is
implementation of a needed scientific identity boundary, not complete runtime
dependency/context/capacity/independent-audit qualification. Dormant driver
denial stays; original120/20/new8 and48unexecuted unchanged.
