"""Bind the unchanged delayed-observation actors on the physically verified map."""
import importlib
import os
from pathlib import Path
import sys
from types import FunctionType

import numpy as np

from dispatch import EXP, OUT, ROOT, load

sys.path.insert(0, str(EXP / "v2513_heldout_map_native_admission"))
from scene import bind_layout


def make_vehicle(drive, output, task, known):
    original_path = str(Path("/home/linghu/catkin_ws/src/mk-mini"))
    assert os.getcwd() == original_path and os.environ["PHASE_REPO"] == str(ROOT)
    sys.path[:0] = [original_path + "/experiments/phase_rpccr_p0b64_v1",
                    str(EXP / "v858_nav2_verified"), str(drive.OLD)]
    import json

    os.environ.update({
        "PHASE_FIELD_CASE": task["case_id"],
        "PHASE_TASK_START_XY": json.dumps(task["start_xy"]),
        "PHASE_TASK_START_YAW": str(task["start_yaw"]),
        "PHASE_COURSE_PHASE": str(task["phase"]),
    })
    from action_snapshot_worker import B

    guard = B.write_guard
    B.write_guard = FunctionType(guard.__code__, dict(guard.__globals__, OUT=output))
    module = importlib.import_module("vehicle")
    motion = load(EXP / "v2299_visible_crossing_reference/scene.py")
    motion.ACTOR_TASK = task
    canonical_initialize = module.initialize
    previous_motion = sys.modules.get("dynamic_scene")
    changes = []

    def initialize(seed, directory):
        context, native = canonical_initialize(seed, directory)
        changes.extend(bind_layout(context, module.mj, task, known))
        return context, native

    class DynamicHeldOutVehicle(module.Vehicle):
        def check(self):
            if self.count == 0:
                self.known = known
                self.case = {**self.case, "start_xy": task["start_xy"], "goal_xy": task["goal_xy"],
                             "yaw": task["start_yaw"], "layout_id": task["layout_id"]}
                setup = self.out / "SETUP.json"
                packet = json.loads(setup.read_bytes())
                packet.update(known=known, case=self.case)
                module.dump(setup, packet)
            return super().check()

    module.initialize = initialize
    sys.modules["dynamic_scene"] = motion
    try:
        vehicle = DynamicHeldOutVehicle(output / "vehicle", task["case_id"], task["seed"], dynamic=True)
    finally:
        module.initialize = canonical_initialize
        if previous_motion is None:
            del sys.modules["dynamic_scene"]
        else:
            sys.modules["dynamic_scene"] = previous_motion
    assert len(changes) == 2 and vehicle.actor is not None
    return vehicle, changes

