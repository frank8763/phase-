# Bounded static analytic dependency diagnosis

V2185 is closed, immutable and not retried. Its loader correctly refused a
file absent from the frozen scope before any Predictor construction. This
scope inspects source text and AST only, with no repository module execution,
qualification, model import, prediction, DLL, physics or source upload.

Build a conservative graph from the original q and response entry files.
Follow explicit repository/local Python path literals and import candidates
within the source-declared sys.path directories. Bound to 256 files, 8MiB
source and 64KiB serialized result; reject overflow. Preserve ambiguities and
unresolved imports. This is an overapproximation, NOT an exact import-order,
sys.modules alias or runtime side-effect proof. In particular, declarations
inside uncalled functions remain in the graph and are labelled as such.

Report missing inherited pins in one batch, source hashes and top-level
executable-call witnesses. Never use this graph as a numerical permit or add
one missing pin and rerun the old owner. A future minimal binding would need
complete function/global closure, exact originals, parameter/data ownership,
alias and import-side-effect checks and separate source/runtime admission.

Output uses only the precharged32KiB existing S2152 metadata allocation,
joint S2152+S2181 cap2MiB unchanged. No new run root or capacity credit.
