# A viewpoint screen with the recorded experiment start

V2418 stopped before evaluating any registered viewpoint because the
archived setup's generic arena case coordinates were used at its
first-scan assertion. Keep the original failure. Bind the actual read-back
task coordinates to the recorded first measurement and retry only the
unused geometry rows in a new namespace. Use the same two starts,
registered offsets, clock, tolerance and complete actor-sweep geometry.
No physical or formal steps. One CPU4 invocation, at most 90 seconds.
CPU5 publishes the old failure and the subsequent geometry jointly.
