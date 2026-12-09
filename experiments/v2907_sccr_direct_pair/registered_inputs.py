"""Bind V2907 task inputs to the recorded public reference geometry."""

from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2907_sccr_direct_pair.metrics import METHODS


ROOT, DESIGN = inputs.ROOT, inputs.DESIGN
RUNS = ROOT / "runs"
OUT = RUNS / "v2907_sccr_direct_pair"
QUALIFICATION_TASKS = ("D101_static", "D202_static", "D101_dynamic_A", "D301_dynamic_A")


def geometry_module():
    sys.path.insert(0, str(DESIGN))
    try:
        from experiments.v2852_confirmation_redesign import geometry
    finally:
        sys.path.pop(0)
    return geometry


class RegisteredInputs:
    def __init__(self):
        inputs.verify_design()
        checkpoint = inputs.read(OUT / "PREPARATION_CHECKPOINT.json")["local_sha256"]
        pair_paths = [OUT / "REGISTRATION.json", OUT / "GEOMETRY.json"]
        for path in pair_paths:
            if inputs.digest(path.read_bytes()) != checkpoint[str(path.relative_to(ROOT))]:
                raise ValueError("V2907 registration or screened geometry changed")
        pair, pair_geometry = map(inputs.read, pair_paths)
        if pair_geometry["registration_sha256"] != checkpoint[str(pair_paths[0].relative_to(ROOT))]:
            raise ValueError("V2907 geometry does not bind the registered inputs")
        original = inputs.read(DESIGN / "REGISTRATION.json")
        original_tasks = inputs.read(DESIGN / "TASKS.json")["tasks"]
        original_geometry = inputs.read(RUNS / "v2852_confirmation_redesign/GEOMETRY.json")
        self.layouts = {row["layout_id"]: row for row in [*pair["layouts"], *original["layouts"]]
                        if row["split"] in ("development", "sccr_pair")}
        registered_tasks = [row for row in original_tasks if row["task_id"] in QUALIFICATION_TASKS]
        self.tasks = {row["task_id"]: row for row in [*pair["tasks"], *registered_tasks]}
        self.geometry = {row["layout_id"]: row for row in [*pair_geometry["layouts"], *original_geometry["layouts"]]}
        self.formal_order = [(row["task_id"], row["method"]) for row in pair["assignments"]]
        self.reference = geometry_module()

    def bind(self, task_id, method):
        if method not in METHODS:
            raise ValueError("Unknown registered V2907 method")
        task = self.tasks[task_id]
        layout = self.layouts[task["layout_id"]]
        expected_split = "development" if task_id in QUALIFICATION_TASKS else "sccr_pair"
        if layout["split"] != expected_split:
            raise ValueError("Qualification and formal inputs have different registration scopes")
        witness = self.geometry[layout["layout_id"]]
        rear, body, _, _ = self.reference.reference(layout)
        digest = inputs.digest(self.reference.path_bytes(rear))
        if not witness["geometry_passed"] or digest != witness["reference"]["path_sha256"]:
            raise ValueError("The registered public reference failed its hash or geometry check")
        case = {**task, "case_id": "WEST_EAST", "seed": task["sensor_seed"], "method": method,
                **{field: layout[field] for field in ("start_xy", "goal_xy", "start_yaw", "goal_yaw")},
                "path": rear[:, :3].tolist()}
        return layout, case, body[:, :2].tolist(), digest


def main():
    assert os.sched_getaffinity(0) == {4}
    source = RegisteredInputs()
    fixtures = [(task, method) for task in QUALIFICATION_TASKS for method in METHODS]
    assert len(fixtures) == 8 and len(set(source.formal_order)) == len(source.formal_order) == 96
    rows = {}
    for scope, arms in (("qualification", fixtures), ("formal", source.formal_order)):
        checks = []
        for task, method in arms:
            layout, public, body_path, digest = source.bind(task, method)
            assert len(body_path) == len(public["path"]) == 2001
            evaluator = inputs.evaluator_inputs(layout, public, "")
            checks.append({"task_id": task, "method": method, "reference_sha256": digest,
                           "sensor_seed": evaluator["sensor"]["seed"], "actor_phase_rad": public["actor_phase_rad"]})
        rows[scope] = checks
    print(json.dumps({
        "status": "REGISTERED_V2907_INPUTS_BOUND_OFFLINE",
        "readout": rows,
        "new_vehicle_steps": 0,
        "heldout_outcomes_read": 0,
        "source_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
    }, indent=2))


if __name__ == "__main__":
    main()
