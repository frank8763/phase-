"""Bind the V2852 public static field to the already qualified Phase plant."""

import json
from pathlib import Path
import sys
from types import SimpleNamespace
from xml.etree import ElementTree as ET

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
from experiments.v2855_confirmation_offline_runtime_adapters.observation import lidar_packet


def scene(context, mj, task, known):
    from experiments.v2513_heldout_map_native_admission.scene import preserve_vehicle

    env = context["env"]
    old, state = env.model, env.data
    assert state.time == 0.
    tree = ET.parse(context["xml"])
    tree.getroot().find("compiler").set("meshdir", str(
        ROOT / "runtime/mk-mini/training/assets/mkmini_real/meshes_fixed"))
    world = tree.getroot().find("worldbody")
    edits = []
    for group, kind in (("known_rectangles", "rect"), ("known_circles", "circle")):
        for i, row in enumerate(known[group]):
            name = f"real_{kind}_obs_{i}"
            box, = world.findall(f"geom[@name='{name}']")
            geom = old.geom(name)
            length = 2 if kind == "rect" else 1
            previous = [*geom.pos[:2], *geom.size[:length]]
            if previous == row:
                continue
            assert int(geom.bodyid[0]) == 0
            box.set("pos", " ".join(map(str, (*row[:2], geom.pos[2]))))
            rest = geom.size[length:3 if kind == "rect" else 2]
            box.set("size", " ".join(map(str, (*row[2:], *rest))))
            edits.append((geom.id, name, row))
    target = Path(context["out"]) / "V2852_STATIC.xml"
    tree.write(target, encoding="unicode")
    model = mj.MjModel.from_xml_path(str(target))
    assert all(old.geom(i).name == model.geom(i).name for i in range(old.ngeom))
    preserve_vehicle(old, model, edits)
    spec = mj.mjtState.mjSTATE_INTEGRATION
    initial = np.zeros(mj.mj_stateSize(old, spec))
    mj.mj_getState(old, state, initial, spec)
    data = mj.MjData(model)
    mj.mj_setState(model, data, initial, spec)
    mj.mj_forward(model, data)
    for obj in env._phase19_object_chain():
        for name, value in list(vars(obj).items()):
            if value is old:
                setattr(obj, name, model)
            elif value is state:
                setattr(obj, name, data)
        if "goal_xy" in vars(obj):
            obj.goal_xy = np.asarray(task["goal_xy"], dtype=np.float32)
    assert env.model is model and env.data is data
    from scene_sensors import synchronize_sensor_arrays

    synchronize_sensor_arrays(env, known["known_rectangles"], known["known_circles"], [])
    context["xml"] = target


def packet(sensor, known, tick, time_s, body, rays, corrupt):
    x, y, yaw = body[:3]
    raw = rays(SimpleNamespace(
        robot_xy=np.asarray([x, y], np.float32), robot_yaw=float(np.float32(yaw)),
        map_min=-5., map_max=5., rect_obstacles=np.asarray(known["known_rectangles"], np.float32),
        circle_obstacles=np.asarray(known["known_circles"], np.float32),
    ), num_rays=32, max_range=3.)
    return lidar_packet(sensor, tick, time_s, (x, y), yaw, raw, corrupt)


def create(driver, drive, task, known, sensor):
    legacy = Path("/opt/phase-user/catkin_ws/src/mk-mini")
    sys.path[:0] = [str(legacy / "experiments/phase_rpccr_p0b64_v1"),
                    str(ROOT / "experiments/v858_nav2_verified"), str(driver.OLD)]
    import vehicle as module

    original_init, original_vehicle, original_known = module.initialize, module.Vehicle, driver.pilot.KNOWN
    known_path = drive / "PUBLIC_MAP.json"
    module.dump(known_path, known)

    def initialize(seed, directory):
        context, native = original_init(seed, directory)
        scene(context, module.mj, task, known)
        return context, native

    class StaticVehicle(original_vehicle):
        def check(self):
            if self.count == 0:
                self.known = known
                self.case = {**self.case, "start_xy": task["start_xy"], "goal_xy": task["goal_xy"],
                             "yaw": task["start_yaw"], "layout_id": task["layout_id"]}
                setup_file = self.out / "SETUP.json"
                setup = json.loads(setup_file.read_bytes())
                module.dump(setup_file, dict(setup, known=known, case=self.case, noise=sensor))
                for prefix, key, count in (("rect", "known_rectangles", 2), ("circle", "known_circles", 1)):
                    for i, row in enumerate(known[key]):
                        geom = self.m.geom(f"real_{prefix}_obs_{i}")
                        np.testing.assert_array_equal([*geom.pos[:2], *geom.size[:count]], row)
            return super().check()

        def scan(self):
            if self.sensor_rows and self.sensor_rows[-1]["native_tick"] == self.count:
                return self.sensor_rows[-1]
            result = packet(sensor, known, self.count, float(self.d.time), self.body(),
                            module.get_lidar_features, module.corrupt)
            self.sensor_rows.append(result)
            return result

    module.initialize, module.Vehicle, driver.pilot.KNOWN = initialize, StaticVehicle, known_path
    try:
        return driver.create_vehicle(drive, task)
    finally:
        module.initialize, module.Vehicle, driver.pilot.KNOWN = original_init, original_vehicle, original_known
