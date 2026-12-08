"""Validate the original assignment order and bind registered input data."""

import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs

DESIGN = inputs.DESIGN
RUNS = ROOT / "runs"
OUT = RUNS / "v2905_confirmation_heldout"
G3 = RUNS / "v2903_confirmation_g3_development_blocks"
G3_FINAL = G3 / "FINAL_G3_CHECKPOINT.json"
CONDITIONS = ("static", "dynamic_A", "dynamic_B")


def read(name):
    return inputs.read(DESIGN / name)


def save(path, value):
    with path.open("xb") as stream:
        stream.write(inputs.encode(value))


def layout_blocks(split):
    registered = {row["assignment_id"]: row for row in read("ASSIGNMENTS.json")["assignments"]
                  if row["split"] == split}
    tasks = {row["task_id"]: row for row in read("TASKS.json")["tasks"] if row["split"] == split}
    plan = read("CPU_BATCH_PLAN.json")
    blocks = [block for block in plan["batches"] if block["split"] == split]
    expected = {"development": 8, "held_out": 40}[split]
    assert len(blocks) == len({b["layout_id"] for b in blocks}) == expected
    assert plan["per_arm_cpu2_cap_s"] == 2400 and plan["per_arm_transport_cap_s"] == 600
    assert plan["cache_bytes_per_active_block"] == 2 * 1024**3
    ordered = []
    for block in blocks:
        assert block["cpu2_cap_s"] == 14 * 2400 and block["absolute_wall_cap_s"] == 42000
        layout = block["layout_id"]
        keys = block["assignment_ids"]
        assert len(keys) == 14 and all(registered[key]["layout_id"] == layout for key in keys)
        for condition in CONDITIONS:
            task_id = f"{layout}_{condition}"
            methods = [registered[key]["method"] for key in keys if registered[key]["task_id"] == task_id]
            assert methods == tasks[task_id]["method_order"]
        ordered.extend(keys)
    assert len(ordered) == len(set(ordered)) == len(registered) == expected * 14
    assert set(ordered) == set(registered)
    return blocks


def bind_assignment(key, split):
    assignment, = [row for row in read("ASSIGNMENTS.json")["assignments"] if row["assignment_id"] == key]
    task, = [row for row in read("TASKS.json")["tasks"] if row["task_id"] == assignment["task_id"]]
    layout, = [row for row in read("REGISTRATION.json")["layouts"] if row["layout_id"] == task["layout_id"]]
    assert assignment["split"] == task["split"] == layout["split"] == split
    sys.path.insert(0, str(DESIGN))
    from geometry import path_bytes, reference

    rear, _, _, _ = reference(layout)
    geometry = inputs.read(RUNS / "v2852_confirmation_redesign/GEOMETRY.json")
    witness, = [row for row in geometry["layouts"] if row["layout_id"] == task["layout_id"]]
    assert witness["geometry_passed"] and inputs.digest(path_bytes(rear)) == witness["reference"]["path_sha256"]
    return layout, {**task, "case_id": "WEST_EAST", "seed": task["sensor_seed"],
                    **{field: layout[field] for field in ("start_xy", "goal_xy", "start_yaw", "goal_yaw")},
                    "path": rear[:, :3].tolist(), "method": assignment["method"]}


def grids():
    inputs.verify_design()
    assert os.sched_getaffinity(0) == {4}
    sys.path.insert(0, str(ROOT / "experiments/v2854_confirmation_input_adapter"))
    from experiments.v2854_confirmation_input_adapter.check import raster

    template = inputs.read(ROOT / inputs.GRID_TEMPLATE)
    report = RUNS / "v2854_confirmation_input_adapter/GEOMETRY.json"
    witnesses = {row["layout_id"]: row for row in inputs.read(report)["results"]["layouts"]}
    layouts = {row["layout_id"]: row for row in read("REGISTRATION.json")["layouts"]}
    rows = []
    for block in layout_blocks("held_out"):
        key = block["layout_id"]
        witness = witnesses[key]
        public = inputs.public_inputs(layouts[key], witness["reference_sha256"])
        grid = {name: template[name] for name in ("origin", "width", "height", "resolution")}
        grid.update(data=raster(public, template), public_input_sha256=inputs.digest(inputs.encode(public)))
        raw = inputs.encode(grid)
        assert inputs.digest(raw) == witness["grid_sha256"]
        destination = OUT / f"GRIDS/{key}.json"
        if destination.exists():
            assert destination.read_bytes() == raw
        else:
            with destination.open("xb") as stream:
                stream.write(raw)
        rows.append({"layout_id": key, "grid_sha256": witness["grid_sha256"],
                     "reference_sha256": witness["reference_sha256"]})
    save(OUT / "PUBLIC_INPUT_CHECK.json", {"layouts": rows, "assignments": 560, "result_rows_read": 0})


if __name__ == "__main__":
    grids()
