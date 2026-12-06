# Locate the remaining production-expander discrepancy

V2653's derived C++ implementation did not match the production Python
fixture and therefore never entered the search. Repeat only numeric
comparison of the frozen V2653 binary and the frozen Python allocator.
Use the same preserved state, original 15,400 commanded ticks and
same model and controls. Report the first difference in the output
vectors, the preceding output vectors and the signed action at origin.
Do not use either prior rejected trajectory for a physical run.
CPU2 dual-locked isolated analysis at most 300 seconds, CPU5 archival
at most 1,500 seconds. Zero new vehicle integration and formal tasks.
