"""Verify the independent dynamic forecast reconstruction against saved G2 tapes."""

import os
from pathlib import Path

import numpy as np

from audit import CausalTracker, HERE, ROOT, entry, inputs, rows

PROBES = (
    ("v2872_confirmation_g2_d101_dynamic_rpccr", "horizontal_opening", False),
    ("v2878_confirmation_g2_d301_dynamic_axis", "vertical_opening", True),
    ("v2879_confirmation_g2_d301_dynamic_rpccr", "vertical_opening", False),
)


def main():
    assert os.sched_getaffinity(0) == {6}
    runner, _, _, policy = entry.contracts()
    dense = runner.committed.reference.modules()[1]
    cases = []
    for run, family, axis_only in PROBES:
        scope = ROOT / "runs" / run / "drive"
        public = inputs.read(scope / "DECISION_INPUT.json")["public"]
        tracker = CausalTracker(dense.ref.GATES["RP-CCR-AXIS"], public, family)
        packets = rows(scope / "vehicle/SENSORS.json.gz")[:441]
        for packet in packets:
            tracker.observe(packet)
        mode, bounds = tracker.bounds(np.arange(4301) * .01, runner.worker.periodic,
                                      policy.union_belief, axis_only=axis_only)
        decision = inputs.read(scope / "DECISION.json")
        assert mode == decision["forecast"]
        saved = list(map(np.asarray, decision["actor_boxes"]))
        assert all(np.array_equal(new, prior) for new, prior in zip(bounds, saved, strict=True))
        cases.append({"run": run, "past_packets": len(packets), "mode": mode, "upper_lower_exact": True})
    out = ROOT / "runs" / HERE.name
    out.mkdir(exist_ok=True)
    with (out / "SAVED_FORECAST_CHECK.json").open("xb") as stream:
        stream.write(inputs.encode({"passed": True, "cases": cases, "new_model_steps": 0,
                                    "new_native_queries": 0, "formal_assignments": 0}))


if __name__ == "__main__":
    main()
