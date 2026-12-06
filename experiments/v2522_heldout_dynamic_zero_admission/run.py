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
    assert len(changes) == 3 and vehicle.actor is not None
    return vehicle, changes


def main():
    key, stage = sys.argv[1:]
    key = key.replace("-", "_")
    assert stage == "measure" and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    shell = load(EXP / "v2323_global_static_pair/dispatch.py")
    driver = load(EXP / "v2330_static_terminal_alignment/paired_drive.py")
    dense = load(EXP / "v2390_dense_causal_prospective/run.py")
    from adaptive import TIMES

    scope = OUT / key
    task, known = (shell.read(scope / name) for name in ("TASK.json", "PUBLIC_MAP.json"))
    drive = scope / "REFERENCE/drive"
    drive.mkdir(parents=True)
    with shell.locks():
        source = shell.read(OUT / "SOURCE_READBACK.json")
        assert all(driver.pilot.sha(ROOT / name) == sha for name,sha in source["files"].items())
        vehicle, changes = make_vehicle(driver, drive, task, known)
        packet = vehicle.scan()
        result = vehicle.finish()
        assert result["actual_native"] == result["fully_recorded_native"] == result["bad_contacts"] == 0
        assert packet["native_tick"] == 0 and result["minimum_actual_clearance_m"] >= .15
        for gid, _, row in changes:
            assert np.array_equal(vehicle.m.geom_pos[gid,:2], row[:2])
            assert np.array_equal(vehicle.m.geom_size[gid,:2], row[2:])
        setup = shell.read(vehicle.out / "SETUP.json")
        expected = np.asarray(task["actor"]["anchor_xy"]) + (
            np.asarray(task["actor"]["axis_xy"]) * task["actor"]["amplitude_m"] * np.sin(task["phase"])
        )
        mocap = vehicle.d.mocap_pos[setup["actor"]["mocap_id"],:2]
        assert float(np.max(np.abs(expected - mocap))) <= 1.e-8
        # These runs use a public strip and do not initialize a tracker from motion truth.
        public = {k: setup[k] for k in ("known", "limits", "slew_per_second", "actuator_ids")}
        gate = dense.ref.GATES["RP-CCR-AXIS"](public)
        size = (len(TIMES), 1, 2)
        forecast = {"lo": np.broadcast_to([-2.8,-5.], size), "hi": np.broadcast_to([-2.1,5.], size)}
        hold, _ = gate.try_pulse(dense.base.current_origin(vehicle), 0, forecast)
        assert hold["required_raw_m"] == 0.24353421020226934 and hold["native"] == 0
        driver.pilot.write(drive / "RESULT.json", {
            "passed": bool(hold["admitted"]), "condition": key, "native_zero_actual_packet": True,
            "new_physical_steps": 0, "new_formal_outcomes": 0,
            "actual_zero_model_sha256": setup["model_sha256"],
            "initial_actor_mocap_error_m": float(np.max(np.abs(expected-mocap))),
            "static_geometry_ids": [i for i, _, _ in changes],
            "complete_stop_from_public_strip": hold, "initial_actual_clearance_m": result["minimum_actual_clearance_m"],
            "truth_use": "independent model check only",
        })


if __name__ == "__main__":
    main()
