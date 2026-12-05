# RP-CCR search-cap diagnostic

This is a bounded entry diagnostic following the `common_01` horizon pilot.
The prior RP-CCR lane stopped before vehicle control because the analytical
search reached its 20-second wall cap after 69,643 expansions. This diagnostic
uses the same frozen task, map, measured packet, geometry, safety checks and
controller projection. It changes only the diagnostic search budget to a
60-second wall cap and 300,000 expansions. It does not alter safety margins,
goal tests, actuator limits, or the formal V2281 denominator.

The result is classified as entry evidence. A search completion does not imply
navigation success. Any physical run still requires complete record, exact
replay, independent audit and remote closure.
