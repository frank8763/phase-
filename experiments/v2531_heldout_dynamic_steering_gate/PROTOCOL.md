# Bind the production steering predictor to the causal actor envelope

Use both V2526 held-out departure roots at native 2,800, with
identical measured history for both original dynamic forecasters.
Select three fixed requests from the archived arrived V2514 reference:
the first command, the first yaw rate at least +0.025 rad/s, and the
first yaw rate at most -0.025 rad/s. These were steps 0, 2825 and 4900.
Try those requests on the actual held departure roots. Each trial
uses the original five positive-command steps and 2,200 zero-command
steps. Compare all C++ pose/actuator samples against the independently
bound Python predictor to 1e-8 and use time-aligned actor outer sets for
all 2,206 samples including the root. Respect the unchanged prediction
and physical floors, motion legality and allocator. Independently
verify fit to actor truth after the decision and lower-bound correctness
against exact actor-disk distance over the common predicted poses.
Archive every trial, including rejection. No model integration.

Passage qualification here is only for the three departure commands.
A separate five-step recertified moving reference will use live packets
and the same stop contract. One isolated CPU2 child under the original
dual lock, at most 480 seconds. CPU5 freezes inputs, actually reads back
Git and the independent Release, and cleans verified transport files
within 900 seconds. Phase only.
