"""Check all five measured leg entries with the frozen signed screen."""
import hashlib
import math
import os
import sys

import numpy as np

from dispatch import EXP, GRID, KEY, ORIGINAL, OUT, PRIOR, QUALIFICATION, ROOT, load


def scoped(folder, filename, name):
    current = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(folder / "dispatch.py", f"{name}_inputs")
        return load(folder / filename, name)
    finally:
        sys.modules["dispatch"] = current


def screen():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for path, sha in manifest.items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha, path
        capture = scoped(EXP / ORIGINAL.name, "run.py", "phase_v2683_original_capture")
        runner = capture.bind(KEY, "run.py", "phase_v2683_reference_policy")
        modules = runner.committed.reference.modules()
        driver, dense, _, _ = modules
        sys.path.insert(0, str(driver.OLD))
        native = scoped(EXP / "v2469_dynamic_native_proposal_binding", "run.py", "phase_v2683_native_view")
        qualifier = scoped(EXP / "v2644_staggered_signed_native_entry", "run.py", "phase_v2683_frozen_qualifier")
        qualifier.GRID, qualifier.OUT = GRID, OUT
        folder = ORIGINAL / KEY / "drive/vehicle"
        setup = base.read(folder / "SETUP.json")
        task = base.read(QUALIFICATION / KEY / "TASK.json")
        result = base.read(PRIOR / "drive/RESULT.json")
        vehicle, _, _, _, commands, _ = runner.worker.prefix.recorded_vehicle(folder, setup, dense)
        path = np.asarray(task["signed_path"])
        cuts = [0, *(np.flatnonzero(np.diff(path[1:, 3])) + 1), len(path) - 1]
        legs = result["observed_outcome"]["executed_gears"]
        assert len(cuts) == len(legs) + 1 == 6
        roots, tick = {}, 0
        for (start, end), leg in zip(zip(cuts[:-1], cuts[1:]), legs, strict=True):
            gear = leg["gear"]
            assert np.all(path[start + 1:end + 1, 3] == gear) and leg["stop_native"] == 2200
            while vehicle.count < tick:
                row = commands[vehicle.count]
                vehicle.step(row[1], row[2], row[5])
            assert vehicle.maximum_ctrl_error <= 1e-8
            active = path[start:end + 1, :3].tolist()
            x, y, yaw = active[-1]
            bound = {**task, "path": active, "leg": active, "goal_xy": [x + .3 * math.cos(yaw), y + .3 * math.sin(yaw)],
                     "goal_yaw": yaw}
            label = f"leg{len(roots) + 1}"
            roots[label] = qualifier.terminal_screen(runner, driver, native, modules, manifest, vehicle, setup, bound, label, gear)
            tick += leg["motion_native"] + leg["stop_native"]
        assert tick == result["observed_outcome"]["physical_steps"]
        output = OUT / "drive"
        output.mkdir()
        base.record.save(output / "RESULT.json", base.record.transport.encoded({"completed": True, "roots": roots,
            "new_formal_assignments": 0, "new_physical_steps": 0, "saved_states_advanced": vehicle.count}))


if __name__ == "__main__":
    if sys.argv[1:] == ["grid"]:
        grid = load(EXP / "v2678_prospective_static_four_methods/grid.py", "phase_v2683_public_grid")
        grid.main()
    else:
        assert sys.argv[1:] == ["east", "saved"]
        screen()
