"""Bind the frozen V2852 actor to the registered Phase physical model."""

import importlib.util
import json
import math
import os
from pathlib import Path
import sys
from types import FunctionType, SimpleNamespace
from xml.etree import ElementTree as ET

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
from experiments.v2855_confirmation_offline_runtime_adapters.scene import actor_position
from experiments.v2860_confirmation_g2_first_probe import plant as static


class Actor:
    """Keep registered actor truth in the plant and evaluator."""

    def __init__(self, config, env, known, mj):
        self.config = config
        self.env = env
        self.known = known
        self.mj = mj
        self.last = None

    def xy(self, time):
        return np.asarray(actor_position(self.config, float(time)))

    def apply(self, model, data):
        index = self.config["mocap_id"]
        data.mocap_pos[index] = [*self.xy(data.time), 0.]
        data.mocap_quat[index] = [1., 0., 0., 0.]

    def synchronize(self, model, data):
        from scene_sensors import synchronize_sensor_arrays

        xy = self.xy(data.time)
        if self.last is not None:
            assert np.linalg.norm(xy - self.last) <= self.config["maximum_speed_m_s"] * model.opt.timestep + 1e-8
        self.last = xy
        self.apply(model, data)
        self.mj.mj_kinematics(model, data)
        self.mj.mj_collision(model, data)
        synchronize_sensor_arrays(self.env, self.known["known_rectangles"], self.known["known_circles"],
                                  [[*xy, self.config["radius_m"]]])


def add_actor(context, env, known, registered, mj):
    assert registered["radius_m"] == .10 and registered["maximum_speed_m_s"] <= .0715
    old, old_data = env.model, env.data
    assert old_data.time == 0. and old.nmocap == 0
    tree = ET.parse(context["xml"])
    world = tree.getroot().find("worldbody")
    geom, = world.findall("geom[@name='real_circle_obs_10']")
    world.remove(geom)
    x, y = actor_position(registered, 0.)
    node = ET.SubElement(world, "body", name="phase_dynamic_actor", mocap="true", pos=f"{x} {y} 0")
    geom.attrib.update(pos="0 0 .22", size=".10 .20", contype="1", conaffinity="1", rgba=".9 .25 .08 1")
    node.append(geom)
    filename = Path(context["out"]) / "V2852_DYNAMIC.xml"
    tree.write(filename, encoding="unicode")
    model = mj.MjModel.from_xml_path(str(filename))
    for key in ("nq", "nv", "nu", "ngeom", "njnt", "nmesh", "nsensor"):
        assert getattr(model, key) == getattr(old, key), key
    assert model.nbody == old.nbody + 1 and model.nmocap == 1
    old_id, new_id = old.geom("real_circle_obs_10").id, model.geom("real_circle_obs_10").id
    original = [i for i in range(old.ngeom) if i != old_id]
    compiled = [i for i in range(model.ngeom) if i != new_id]
    for a, b in zip(original, compiled, strict=True):
        assert old.geom(a).name == model.geom(b).name and old.geom_bodyid[a] == model.geom_bodyid[b]
    for i in range(old.nbody):
        assert old.body(i).name == model.body(i).name
    geom_fields = ("geom_pos", "geom_quat", "geom_size", "geom_friction", "geom_solref",
                   "geom_solimp", "geom_margin", "geom_gap", "geom_contype", "geom_conaffinity", "geom_rgba")
    for field in geom_fields:
        getattr(model, field)[compiled] = getattr(old, field)[original]
    for field in ("body_pos", "body_quat", "body_mass", "body_inertia", "body_ipos", "body_iquat"):
        getattr(model, field)[:old.nbody] = getattr(old, field)
    for field in ("qpos0", "dof_damping", "dof_frictionloss", "dof_armature", "actuator_gainprm",
                  "actuator_biasprm", "actuator_forcerange", "actuator_ctrlrange", "jnt_range", "jnt_limited"):
        getattr(model, field)[:] = getattr(old, field)
    for field in ("timestep", "integrator", "solver", "iterations", "tolerance", "cone", "jacobian", "gravity"):
        setattr(model.opt, field, getattr(old.opt, field))
    data = mj.MjData(model)
    for field in ("qpos", "qvel", "ctrl", "act", "qacc_warmstart"):
        getattr(data, field)[:] = getattr(old_data, field)
    data.time = old_data.time
    for child in env._phase19_object_chain():
        for key, value in list(vars(child).items()):
            if value is old:
                setattr(child, key, model)
            elif value is old_data:
                setattr(child, key, data)
    assert env.model is model and env.data is data
    actor = Actor(dict(registered, mocap_id=int(model.body("phase_dynamic_actor").mocapid[0]),
                       actor_geom_id=new_id), env, known, mj)
    actor.apply(model, data)
    mj.mj_forward(model, data)
    actor.synchronize(model, data)
    context["xml"] = filename
    return actor


def create(driver, drive, task, known, sensor, actor):
    legacy = Path("/opt/phase-user/catkin_ws/src/mk-mini")
    assert Path.cwd() == legacy and os.environ["PHASE_REPO"] == str(ROOT)
    sys.path[:0] = [str(legacy / "experiments/phase_rpccr_p0b64_v1"),
                    str(ROOT / "experiments/v858_nav2_verified"), str(driver.OLD)]
    os.environ.update(PHASE_FIELD_CASE=task["case_id"], PHASE_TASK_START_XY=json.dumps(task["start_xy"]),
                      PHASE_TASK_START_YAW=str(task["start_yaw"]), PHASE_COURSE_PHASE=str(actor["phase_rad"]))
    from action_snapshot_worker import B
    import vehicle as module

    guard = B.write_guard
    B.write_guard = FunctionType(guard.__code__, dict(guard.__globals__, OUT=drive))
    initialize, previous = module.initialize, sys.modules.get("dynamic_scene")

    def localized(seed, output):
        context, native = initialize(seed, output)
        static.scene(context, module.mj, task, known)
        return context, native

    def setup(context, env, _rect, _circ, _factory, _history, _bindings, mj, max_steer):
        assert abs(float(env.inner.wheel_base) - .6) < 1e-12
        assert abs(max_steer - .42722137342572125) < 1e-12
        return add_actor(context, env, known, actor, mj)

    class DynamicVehicle(module.Vehicle):
        def check(self):
            if self.count == 0:
                self.known = known
                self.case = {**self.case, "start_xy": task["start_xy"], "goal_xy": task["goal_xy"],
                             "yaw": task["start_yaw"], "layout_id": task["layout_id"]}
                path = self.out / "SETUP.json"
                saved = json.loads(path.read_bytes())
                module.dump(path, dict(saved, known=known, case=self.case, noise=sensor))
                assert self.m.nmocap == 1
            return super().check()

        def scan(self):
            if self.sensor_rows and self.sensor_rows[-1]["native_tick"] == self.count:
                return self.sensor_rows[-1]
            circles = [*known["known_circles"], [*self.actor.xy(self.d.time), actor["radius_m"]]]
            public = static.packet(sensor, dict(known, known_circles=circles), self.count,
                                   float(self.d.time), self.body(), module.get_lidar_features, module.corrupt)
            self.sensor_rows.append(public)
            return public

    module.initialize = localized
    sys.modules["dynamic_scene"] = SimpleNamespace(setup=setup)
    try:
        result = DynamicVehicle(drive / "vehicle", task["case_id"], task["seed"], dynamic=True)
        body = result.body()
        assert result.count == result.d.time == 0
        assert math.dist(body[:2], task["start_xy"]) <= 1e-8
        assert abs(math.remainder(body[2] - task["start_yaw"], math.tau)) <= 1e-8
        return result
    finally:
        module.initialize = initialize
        B.write_guard = guard
        if previous is None:
            del sys.modules["dynamic_scene"]
        else:
            sys.modules["dynamic_scene"] = previous
