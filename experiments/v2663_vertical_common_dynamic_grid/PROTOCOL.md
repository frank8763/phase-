# Public map parity at the two measured vertical dynamic stops

The vertical offset corridor moves three public rectangles relative to the
legacy global grid compiled into the default RPP and MPPI frontend.
Use only the actual public geometry recorded in both V2599 east and west
RP-CCR stops. Rebuild the original and held-out grids with the same
certified conservative 0.05 m raster rules as V2643. Verify every cell
and publish the new common grid. At each archived measured stop run the
unaltered RPP and MPPI costmap frontend with the same pose, inflation,
footprint and measured current scan, comparing only the legacy and
actual public grids. Do not use the actor state or future as frontend
information. The two observed actor histories remain distinct.

This CPU4 geometry-only qualification adds no models, native solves,
physical integrations or formal tasks. CPU4 isolated worker limit 120 s.
CPU5 waits for the ongoing serial physical wave to close, freezes
and verifies Git plus independent Release in at most 9,000 s.
