"""Bind a declared static layout before the first Phase physics step."""
import hashlib
import importlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASELINE = ROOT / "experiments/v855_renewal_worker/KNOWN_FIELD.json"
REBUILT_ARRAYS = {"geom_rbound", "geom_aabb", "geom_sameframe"}


def read(path):
    return json.loads(path.read_bytes())


def changed_geometries(model, mj, original, known):
    candidates = [gid for gid in range(model.ngeom) if model.geom_bodyid[gid] == 0
                  and (mj.mj_id2name(model, mj.mjtObj.mjOBJ_GEOM, gid) or "").startswith("real_rect_obs_")]
    changed = []
    for before, after in zip(original["known_rectangles"], known["known_rectangles"], strict=True):
        if before == after:
            continue
        match, = [gid for gid in candidates if np.allclose(
            [*model.geom_pos[gid, :2], *model.geom_size[gid, :2]], before, atol=1.e-7, rtol=0.
        )]
        name = mj.mj_id2name(model, mj.mjtObj.mjOBJ_GEOM, match)
        changed.append((match, name, after))
    assert changed and known["known_circles"] == original["known_circles"]
    return changed


def preserve_vehicle(actual, compiled, changes):
    changed = {row[0] for row in changes}
    for key in dir(actual):
        if key.startswith(("_", "bvh_", "body_bvh", "geom_bvh", "name_")) or key in {"names", "names_map"}:
            continue
        source = getattr(actual, key)
        if not isinstance(source, np.ndarray):
            continue
        target = getattr(compiled, key)
        assert target.shape == source.shape, key
        if key in REBUILT_ARRAYS or key in {"geom_pos", "geom_size"}:
            rows = [i for i in range(actual.ngeom) if i not in changed]
            target[rows] = source[rows]
            assert np.array_equal(target[rows], source[rows]), key
        elif not np.array_equal(target, source):
            assert target.flags.writeable, key
            target[:] = source
            assert np.array_equal(target, source), key
    for key in dir(actual.opt):
        if key.startswith("_"):
            continue
        value = getattr(actual.opt, key)
        if isinstance(value, np.ndarray):
            getattr(compiled.opt, key)[:] = value
        elif isinstance(value, (int, float, np.integer, np.floating)):
            setattr(compiled.opt, key, value)
            assert getattr(compiled.opt, key) == value, key
    for key in ("nq", "nv", "nu", "nbody", "ngeom", "nmesh", "nexclude", "nsensor"):
        assert getattr(actual, key) == getattr(compiled, key), key


def bind_layout(context, mj, task, known):
    env = context["env"]
    actual, state = env.model, env.data
    assert float(state.time) == 0.
    changes = changed_geometries(actual, mj, read(BASELINE), known)
    original = Path(context["xml"])
    target = Path(context["out"]) / "REGISTERED_STATIC_ASSEMBLY.xml"
    tree = ET.parse(original)
    compiler = tree.getroot().find("compiler")
    assert compiler is not None
    compiler.set("meshdir", str(ROOT / "runtime/mk-mini/training/assets/mkmini_real/meshes_fixed"))
    world = tree.getroot().find("worldbody")
    for gid, name, row in changes:
        box = world.find(f"geom[@name='{name}']")
        assert box is not None
        box.set("pos", " ".join(map(str, (*row[:2], actual.geom_pos[gid, 2]))))
        box.set("size", " ".join(map(str, (*row[2:], actual.geom_size[gid, 2]))))
    tree.write(target, encoding="unicode")
    compiled = mj.MjModel.from_xml_path(str(target))
    for gid in range(actual.ngeom):
        assert mj.mj_id2name(actual, mj.mjtObj.mjOBJ_GEOM, gid) == mj.mj_id2name(
            compiled, mj.mjtObj.mjOBJ_GEOM, gid
        ), gid
    preserve_vehicle(actual, compiled, changes)
    spec = mj.mjtState.mjSTATE_INTEGRATION
    data = mj.MjData(compiled)
    native_initial = np.zeros(mj.mj_stateSize(actual, spec))
    mj.mj_getState(actual, state, native_initial, spec)
    mj.mj_setState(compiled, data, native_initial, spec)
    mj.mj_forward(compiled, data)
    for obj in env._phase19_object_chain():
        for name, value in list(vars(obj).items()):
            if value is actual:
                setattr(obj, name, compiled)
            elif value is state:
                setattr(obj, name, data)
        if "goal_xy" in vars(obj):
            obj.goal_xy = np.array(task["goal_xy"], dtype=np.float32)
    assert env.model is compiled and env.data is data and float(data.time) == 0.
    from scene_sensors import synchronize_sensor_arrays

    synchronize_sensor_arrays(env, known["known_rectangles"], known["known_circles"], [])
    context["xml"] = target
    for gid, _, row in changes:
        assert np.array_equal(compiled.geom_pos[gid, :2], row[:2])
        assert np.array_equal(compiled.geom_size[gid, :2], row[2:])
    return changes


def create_vehicle(drive, output, task, known_path):
    import os

    legacy = Path("/home/linghu/catkin_ws/src/mk-mini")
    assert Path.cwd() == legacy and os.environ["PHASE_REPO"] == str(ROOT)
    sys.path[:0] = [str(legacy / "experiments/phase_rpccr_p0b64_v1"),
                    str(ROOT / "experiments/v858_nav2_verified"), str(drive.OLD)]
    module = importlib.import_module("vehicle")
    known = read(known_path)
    assert known["layout_id"] == task["layout_id"]
    original_init, original_vehicle, original_known = module.initialize, module.Vehicle, drive.pilot.KNOWN
    changes = []

    def initialize(seed, directory):
        context, native = original_init(seed, directory)
        changes.extend(bind_layout(context, module.mj, task, known))
        return context, native

    class HeldOutVehicle(original_vehicle):
        def check(self):
            if self.count == 0:
                self.known = known
                self.case = {**self.case, "start_xy": task["start_xy"], "goal_xy": task["goal_xy"],
                             "yaw": task["start_yaw"], "layout_id": task["layout_id"]}
                setup_path = self.out / "SETUP.json"
                setup = read(setup_path)
                setup.update(known=known, case=self.case)
                module.dump(setup_path, setup)
            return super().check()

    module.initialize, module.Vehicle, drive.pilot.KNOWN = initialize, HeldOutVehicle, known_path
    try:
        vehicle = drive.create_vehicle(output, task)
    finally:
        module.initialize, module.Vehicle, drive.pilot.KNOWN = original_init, original_vehicle, original_known
    assert changes
    setup = read(vehicle.out / "SETUP.json")
    proof = {
        "layout_id": task["layout_id"],
        "changed_world_geometries": [{"model_id": gid, "name": name, "xy_and_half_size_m": row}
                                     for gid, name, row in changes],
        "public_map_sha256": hashlib.sha256(known_path.read_bytes()).hexdigest(),
        "model_sha256": setup["model_sha256"], "new_physical_steps": 0,
    }
    module.dump(vehicle.out / "HELDOUT_LAYOUT_BINDING.json", proof)
    return vehicle
