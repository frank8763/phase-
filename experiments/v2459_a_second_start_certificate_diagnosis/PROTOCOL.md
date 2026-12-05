# Diagnose the original V2456 first-certificate mismatch

Use the verified V2456 first packets, full reset and traces to compare
the original and supplementary initial certificate field by field.
Keep the V2456 physical runs and the V2458 failed audit immutable.
This bounded diagnostic carries zero new physical steps. Execute
one isolated CPU2 process under both locks and retain the actual
output on CPU5 through independently verified Git and Release readback.
