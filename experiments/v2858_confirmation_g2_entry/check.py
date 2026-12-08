"""Compile the four registered G2 fixtures and test the direct library entry."""

from contextlib import ExitStack
import ctypes
import fcntl
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2858_confirmation_g2_entry"
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2855_confirmation_offline_runtime_adapters import scene

ASSEMBLY = ROOT / (
    "runs/v2824_north_offset_dynamic_pair/positive-rp-ccr/drive/"
    "vehicle/paired/assets/isolated_indoor.xml"
)
MESHES = ROOT / "runtime/mk-mini/training/assets/mkmini_real/meshes_fixed"
BINDINGS = ROOT / "runs/v2854_confirmation_input_adapter/SCENE.json"
LIBRARIES = {
    "RP-CCR": ("runs/v2653_staggered_rpccr_production_search/solvers/RPCCR_COMMON_ALLOCATOR_SEARCH.so",
               ("expand",)),
    "RPP": ("runs/v2286_rpp_plan_retention/libphase_rpp_sync_retained_plan.so",
            ("phase_rpp_create", "phase_rpp_solve", "phase_rpp_destroy_impl")),
}
ACTUATORS = ("left_front_steer_act", "right_front_steer_act",
             "left_rear_wheel_act", "right_rear_wheel_act")


def save(path, value):
    with path.open("xb") as stream:
        stream.write(inputs.encode(value))


def compile_fixtures(mj, np, drive):
    design = inputs.DESIGN
    layouts = {row["layout_id"]: row for row in inputs.read(design / "REGISTRATION.json")["layouts"]}
    registered = inputs.read(design / "CPU_BATCH_PLAN.json")["qualification_fixtures"]
    bindings = inputs.read(BINDINGS)["results"]
    evaluators = {row["task_id"]: row for row in bindings["evaluator_bindings"]}
    base = ET.parse(ASSEMBLY).getroot()
    world = base.find("worldbody")
    base.find("compiler").set("meshdir", str(MESHES))
    for index, (x, y, hx, hy) in enumerate(inputs.read(ROOT / inputs.BASE_MAP)["known_rectangles"]):
        box = world.find(f"geom[@name='real_rect_obs_{index}']")
        (_, _, z), (_, _, hz) = scene.coordinates(box)
        box.attrib.update(pos=f"{x} {y} {z}", size=f"{hx} {hy} {hz}")
    base_xml = ET.tostring(base)
    reports = []
    for fixture in registered:
        key, condition = fixture["layout_id"], fixture["condition"]
        layout = layouts[key]
        assert layout["split"] == "development"
        task_id = f"{key}_{condition}"
        actor = evaluators[task_id]["actor"]
        raw, changed = scene.overlay(base_xml, bindings["rectangle_edits"][key], actor)
        tree = ET.fromstring(raw)
        for index in (9, 10):
            extra = tree.find(f"worldbody/geom[@name='real_circle_obs_{index}']")
            if extra is not None:
                extra.attrib.update(contype="0", conaffinity="0")
                x, y, _ = extra.attrib["pos"].split()
                extra.set("pos", f"{x} {y} -10")
        xml = drive / f"{task_id}.xml"
        with xml.open("xb") as stream:
            stream.write(ET.tostring(tree))
        model = mj.MjModel.from_xml_path(str(xml))
        data = mj.MjData(model)
        assert model.opt.timestep == .01
        root = model.joint("base_freejoint")
        assert int(root.qposadr[0]) == int(root.dofadr[0]) == 0
        assert int(root.bodyid[0]) == model.body("mkmini_base").id
        data.qpos[:2] = layout["start_xy"]
        yaw = layout["start_yaw"]
        data.qpos[3:7] = [math.cos(yaw / 2), 0., 0., math.sin(yaw / 2)]
        mj.mj_forward(model, data)
        np.testing.assert_array_equal(data.xpos[int(root.bodyid[0]), :2], layout["start_xy"])
        assert data.time == 0.
        actuator_ids = [model.actuator(name).id for name in ACTUATORS]
        assert len(set(actuator_ids)) == len(ACTUATORS)
        for i, extents in enumerate(layout["known"]["known_rectangles"]):
            geom = model.geom(f"real_rect_obs_{i}")
            np.testing.assert_array_equal([*geom.pos[:2], *geom.size[:2]], extents)
            assert int(geom.bodyid[0]) == 0
        for i, extents in enumerate(layout["known"]["known_circles"]):
            geom = model.geom(f"real_circle_obs_{i}")
            np.testing.assert_array_equal([*geom.pos[:2], geom.size[0]], extents)
            assert int(geom.bodyid[0]) == 0
        assert model.nmocap == int(actor is not None)
        actor_xy = None
        if actor is not None:
            body = model.body("phase_dynamic_actor")
            geom = model.geom("real_circle_obs_10")
            assert int(body.mocapid[0]) >= 0 and int(geom.bodyid[0]) == body.id
            assert geom.size[0] == actor["radius_m"] and int(geom.contype[0]) == 1
            actor_xy = list(scene.actor_position(actor, 0.))
            np.testing.assert_array_equal(data.mocap_pos[int(body.mocapid[0]), :2], actor_xy)
        reports.append({
            "task_id": task_id, "world_rectangles": len(layout["known"]["known_rectangles"]),
            "public_circles": len(layout["known"]["known_circles"]), "changed": changed,
            "actor_xy": actor_xy, "actor_axis": None if actor is None else actor["axis_xy"],
            "body_xy": data.qpos[:2].tolist(), "actuator_ids": actuator_ids,
            "geometry_count": model.ngeom, "integration_steps": 0,
            "xml_sha256": sha256(xml.read_bytes()).hexdigest(),
        })
    return reports


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    with ExitStack() as stack:
        for name in ("v1643_formal_parent_metadata/OWNER.lock", "v648_static_unknown/execution.lock"):
            lock = stack.enter_context((ROOT / "runs" / name).open("rb"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        manifest = inputs.read(OUT / "SOURCE_READBACK.json")
        for name, expected in manifest["files"].items():
            assert sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
        inputs.verify_design()
        drive = OUT / "drive"
        drive.mkdir()
        partial = {"formal_assignments": 0, "solver_calls": 0, "vehicle_steps": 0, "replay_steps": 0}
        try:
            import mujoco
            import numpy as np

            partial["fixtures"] = compile_fixtures(mujoco, np, drive)
            save(drive / "COMPILED_FIXTURES.json", partial["fixtures"])
            partial["libraries"] = []
            for name, (path, symbols) in LIBRARIES.items():
                handle = ctypes.CDLL(str(ROOT / path), mode=ctypes.RTLD_GLOBAL)
                for symbol in symbols:
                    getattr(handle, symbol)
                partial["libraries"].append({"method": name, "path": path, "symbols": symbols})
            partial.update(status="ACTUAL_G2_ENTRY_CHECK_PASSED", mujoco_version=mujoco.__version__)
            save(drive / "RESULT.json", partial)
        except Exception as error:
            partial.update(status="ACTUAL_G2_ENTRY_CHECK_FAILED", error=f"{type(error).__name__}: {error}")
            save(drive / "FAILURE.json", partial)
            raise


if __name__ == "__main__":
    main()
