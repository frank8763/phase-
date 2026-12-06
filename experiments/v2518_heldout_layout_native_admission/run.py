"""Admit one frozen held-out layout using the actual isolated model."""
import json
import os
from pathlib import Path
import sys

import numpy as np

from dispatch import EXP, HERE, OUT, ROOT, load
sys.path.insert(0, str(EXP / "v2513_heldout_map_native_admission"))
from scene import create_vehicle


def main():
    task_id, mode = sys.argv[1:]
    task_id = task_id.replace("-", "_")
    assert mode == "measure"
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    driver = load(EXP / "v2330_static_terminal_alignment/paired_drive.py")
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    scope = OUT / task_id
    read = base.read
    with base.locks():
        proof = read(OUT / "SOURCE_READBACK.json")
        assert all(driver.pilot.sha(ROOT / name) == sha for name, sha in proof["files"].items())
        task = read(scope / "TASK.json")
        layout = scope / "PUBLIC_MAP.json"
        drive = scope / "REFERENCE/drive"
        drive.mkdir(parents=True)
        vehicle = create_vehicle(driver, drive, task, layout)
        packet = vehicle.scan()
        result = vehicle.finish()
        assert packet["native_tick"] == result["actual_native"] == result["fully_recorded_native"] == result["bad_contacts"] == 0
        assert result["minimum_actual_clearance_m"] >= .15 and result["minimum_self_margin_m"] >= -1.e-10
        import mujoco as mj

        audit_model = mj.MjModel.from_binary_path(str(vehicle.out / "scene_model.mjb"))
        audit_data = mj.MjData(audit_model)
        mj.mj_forward(audit_model, audit_data)
        binding = read(vehicle.out / "HELDOUT_LAYOUT_BINDING.json")
        geomgroup = np.array([0, 0, 0, 0, 0, 1], dtype=np.uint8)
        checks = []
        for row in binding["changed_world_geometries"]:
            gid = row["model_id"]
            x, y, hx, hy = row["xy_and_half_size_m"]
            assert mj.mj_id2name(audit_model, mj.mjtObj.mjOBJ_GEOM, gid) == row["name"]
            assert np.array_equal(audit_model.geom_pos[gid, :2], [x, y])
            assert np.array_equal(audit_model.geom_size[gid, :2], [hx, hy])
            assert int(audit_model.geom_contype[gid]) or int(audit_model.geom_conaffinity[gid])
            audit_model.geom_group[:] = 0
            audit_model.geom_group[gid] = 5
            z = audit_model.geom_pos[gid, 2]
            for start, vec in (([x-hx-.45, y, z], [1., 0., 0.]),
                               ([x, y-hy-.45, z], [0., 1., 0.])):
                hit = np.full(1, -1, dtype=np.int32)
                distance = mj.mj_ray(audit_model, audit_data, np.asarray(start), np.asarray(vec),
                                     geomgroup, True, -1, hit)
                assert int(hit[0]) == gid and abs(distance - .45) <= 1.e-8, (row["name"], distance, hit)
                checks.append({"geometry": row["name"], "distance_m": distance})
        driver.pilot.write(drive / "RESULT.json", {
            "passed": True, "new_physical_steps": 0, "new_formal_outcomes": 0,
            "layout_id": task_id, "complete_native_zero_packet": True,
            "model_sha256": binding["model_sha256"], "public_map_sha256": binding["public_map_sha256"],
            "initial_actual_clearance_m": result["minimum_actual_clearance_m"],
            "initial_self_margin_m": result["minimum_self_margin_m"],
            "compiled_geometry_rays": checks,
        })


if __name__ == "__main__":
    main()
