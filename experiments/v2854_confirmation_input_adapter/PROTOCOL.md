# V2854 offline confirmation input adapter

Use the frozen V2852 registration, paths and geometry hashes and V2853
source findings. This wave prepares the input adapter for G1. It performs
three independent checks. CPU4 verifies public raster and rear-axle path
bytes. CPU5 binds the registered rectangle edits and evaluator tasks.
CPU6 checks phase-neutral public inputs, pairing and frozen DWA parameters.

Each check runs once on its assigned Phase core with a 600-second wall cap.
Keep fewer than 4 MiB of receipts in the V2854 run directory. Raster and
reference data are reproducible from the adapter and retained by digest.
All three stages use ordinary offline data and do not import or initialize a
vehicle, controller, physics model, predictor or replay implementation.
There is no execution queue and no CPU2 or Stage work. A failed offline check
gets its own receipt and keeps the frozen V2852 design intact.

The geometry patch is keyed by the canonical base rectangle row for later
named-geom matching. G2 still checks the actual model arrays and loaded
geometry. Evaluator data and public data are distinct structures. The
controller receives the public allowlist. Live loader/namespace isolation,
two-axis tracking, noise injection, DWA call wiring and decision budget
enforcement remain separate G1/G2 tasks.
