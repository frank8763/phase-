"""Materialize the exact frozen G3 development queue without claiming a slot."""

from collections import Counter
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs

OUT = ROOT / "runs/v2886_confirmation_g3_development_plan"
CONDITIONS = ("static", "dynamic_A", "dynamic_B")


def main():
    assert os.sched_getaffinity(0) == {6}
    inputs.verify_design()
    design = inputs.DESIGN
    layouts = inputs.read(design / "REGISTRATION.json")["layouts"]
    tasks = {row["task_id"]: row for row in inputs.read(design / "TASKS.json")["tasks"]}
    assignments = {row["assignment_id"]: row for row in inputs.read(design / "ASSIGNMENTS.json")["assignments"]}
    plan = inputs.read(design / "CPU_BATCH_PLAN.json")
    batches = [batch for batch in plan["batches"] if batch["split"] == "development"]
    assert Counter(row["split"] for row in assignments.values()) == {"development": 112, "held_out": 560}
    dev_layouts = {row["layout_id"] for row in layouts if row["split"] == "development"}
    assert len(batches) == 8 and {batch["layout_id"] for batch in batches} == dev_layouts
    dev_methods, seen = Counter(), set()
    for batch in batches:
        key = batch["layout_id"]
        members = batch["assignment_ids"]
        assert len(members) == 14 and not seen.intersection(members)
        assert batch["cpu2_cap_s"] == 14 * 2400 and batch["absolute_wall_cap_s"] == 14 * 3000
        seen.update(members)
        conditions = Counter()
        for assignment in members:
            row = assignments[assignment]
            task = tasks[row["task_id"]]
            assert row["split"] == task["split"] == "development"
            assert row["layout_id"] == task["layout_id"] == key
            conditions[task["condition"]] += 1
            dev_methods[row["method"]] += 1
        assert conditions == {"static": 4, "dynamic_A": 5, "dynamic_B": 5}
        for condition in CONDITIONS:
            task = tasks[f"{key}_{condition}"]
            actual = [assignments[assignment]["method"] for assignment in members
                      if assignments[assignment]["task_id"] == task["task_id"]]
            assert actual == task["method_order"]
    assert seen == {row["assignment_id"] for row in assignments.values() if row["split"] == "development"}
    assert dev_methods == {"RP-CCR": 24, "RPP": 24, "DWA": 24, "MPPI": 24, "RP-CCR-AXIS": 16}
    record = {"passed": True, "scope": "G3_DEVELOPMENT_QUEUE_READONLY",
              "development_batches_in_registered_order": batches, "development_assignments": len(seen),
              "heldout_assignments": 560, "new_claims": 0, "formal_outcomes_read": 0}
    with (OUT / "CHECK.json").open("xb") as stream:
        stream.write(inputs.encode(record))


if __name__ == "__main__":
    main()
