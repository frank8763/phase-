# Real inheritance and parameter ownership graph, preparation

One CPU0/120s source/AST and JSON comparison pass; no original import, exec,
class creation, Predictor, allocator, geometry or FFI evaluation. Preserve
tested V2193 linker bytes. Register actual Predictor and Adapter parent edges,
exact class AST hashes and the original parameter-file ownership. Identify
the dynamic adapter replacements and measured-origin initializer chain.

This graph is NOT complete runtime/MRO/global closure. In particular the
original base Adapter contains a function-local CommandMap import: V2193's
strict no-import slice policy correctly rejects it. Do not delete that dormant
constructor, weaken the importer or pretend it is already bound. A separate
design may preserve the complete class body while denying any attempted
constructor-local import before it executes; that design and its real source
ownership would need qualification. No such execution is authorized here.

Preserve every parked/high-speed/reverse branch and original constants. No
synthetic base class may stand in for a real one. Remaining module views,
global attributes, geometry functions, parameter reads, initializer aliases,
runtime provenance and admission remain explicit blockers. Do not retry
closed V2185, V2188, V2189 or V2183.

32KiB existing S2152 metadata; original joint2MiB cap unchanged. Output records
small source/AST hashes and edges, not duplicated source declarations. Original
120/20/new8 counts unchanged; all production execution remains denied.
