"""Acquire the shared V2907 sensor channels at one measured plant tick."""

from hashlib import sha256
import os
from types import SimpleNamespace

import numpy as np

from experiments.v2170_sccr_live_source_scope.private_snapshot import world_from_arrays
from experiments.v2170_sccr_live_source_scope.union_features import blocks as frozen_ray_blocks
from experiments.v2176_sccr_common_plant_component.assemble import DEPTH, function
from experiments.v2907_sccr_direct_pair.observation import ROOT, shared_frame
from experiments.v2907_sccr_direct_pair.stationary import validate_root


CAMERA = "d435i_depth_camera"
CAMERA_SHAPE = (64, 64)
MODEL_FIELDS = ("geom_size", "geom_type", "geom_bodyid", "body_mocapid", "geom_pos")
DATA_FIELDS = ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat")


def ray_blocks(root, scan, world, noise):
    """Apply the frozen channel extraction and verify the registered metered scan."""
    if (set(noise) != {"seed", "call_offset", "cadence_native_ticks"}
            or noise["call_offset"] != 0 or noise["cadence_native_ticks"] != 5):
        raise ValueError("SCCR channels require the registered common sensor clock")
    validate_root(root, scan["native_tick"])
    measured = {"native": root["native_tick"], "sim_time": root["sim_time"], "body": root["body"]}
    # The auxiliary depth noise uses its own frozen noise domain at the shared tick.
    offsets = {"lidar_call": noise["call_offset"], "depth_call": noise["call_offset"]}
    return frozen_ray_blocks(np, measured, world, scan, noise["seed"], offsets)


def depth_reducer(expected_sha256):
    """Use the historical 24-bin transform on a separately checked depth frame."""
    if sha256(DEPTH.read_bytes()).hexdigest() != expected_sha256:
        raise ValueError("Frozen depth extractor source changed")
    extract = function(DEPTH, "_get_depth_features", {"np": np})

    def reduce(raw):
        if raw.shape != CAMERA_SHAPE or raw.dtype != np.float32 or not np.isfinite(raw).all():
            raise ValueError("The shared camera did not supply a finite 64 by 64 depth frame")
        cached = SimpleNamespace(update_scene=lambda *args, **kwargs: None,
                                 enable_depth_rendering=lambda: None, render=lambda: raw,
                                 disable_depth_rendering=lambda: None)
        env = SimpleNamespace(depth_camera_id=0, depth_feature_dim=24, depth_max_range=5.,
                              renderer=cached, data=None, depth_camera_name=CAMERA)
        return extract(env)

    return reduce


def capture_camera(renderer, data):
    """Read RGB and depth from the same scene without changing the plant."""
    renderer.update_scene(data, camera=CAMERA)
    rgb = renderer.render().copy()
    renderer.enable_depth_rendering()
    try:
        depth = renderer.render().copy()
    finally:
        renderer.disable_depth_rendering()
    if rgb.shape != (*CAMERA_SHAPE, 3) or rgb.dtype != np.uint8:
        raise ValueError("The shared camera did not supply a 64 by 64 RGB frame")
    return rgb, depth


class SharedSensorSource:
    """The common plant owns the renderer, clock, scan and current mocap."""

    def __init__(self, vehicle, renderer, known, noise, actor_ids, *, depth_sha256):
        if os.sched_getaffinity(0) != {2} or os.environ.get("PHASE_REPO") != str(ROOT):
            raise ValueError("Live paired sensors require the isolated Phase vehicle process")
        if vehicle.m.camera(CAMERA).id < 0 or vehicle.m.nmocap != int(actor_ids is not None):
            raise ValueError("The vehicle camera or current mocap binding differs")
        self.vehicle = vehicle
        self.renderer = renderer
        self.known = known
        self.noise = noise
        self.actor_ids = actor_ids
        self.depth = depth_reducer(depth_sha256)
        self.last_tick = -1

    def capture(self, root, scan, budget):
        budget.remaining()
        vehicle = self.vehicle
        tick = vehicle.count
        validate_root(root, tick)
        if (tick <= self.last_tick or root["body"] != list(vehicle.body())
                or root["sim_time"] != float(vehicle.d.time)
                or not vehicle.sensor_rows or vehicle.sensor_rows[-1] != scan):
            raise ValueError("The shared acquisition lacks a fresh measured origin")
        before = {name: np.asarray(getattr(vehicle.d, name)).copy() for name in DATA_FIELDS}
        measured = {"native": tick, "sim_time": root["sim_time"], "body": root["body"]}
        if self.actor_ids is None:
            world = {"native": tick, "sim_time": measured["sim_time"], "bounds": [-5., 5.],
                     "rectangles": self.known["known_rectangles"],
                     "circles": self.known["known_circles"]}
        else:
            arrays = {name: getattr(vehicle.m, name) for name in MODEL_FIELDS}
            arrays.update({name: before[name] for name in ("mocap_pos", "mocap_quat")})
            world = world_from_arrays(np, measured, self.known, arrays, self.actor_ids)
        values, profile = ray_blocks(root, scan, world, self.noise)
        budget.remaining()
        rgb, depth = capture_camera(self.renderer, vehicle.d)
        values["rendered_depth24"] = self.depth(depth).tolist()
        if (vehicle.count != tick or float(vehicle.d.time) != measured["sim_time"]
                or any(not np.array_equal(before[name], getattr(vehicle.d, name)) for name in DATA_FIELDS)):
            raise ValueError("Shared sensor acquisition changed the measured plant state")
        budget.remaining()
        frame = shared_frame(root, scan, values)
        self.last_tick = tick
        return frame, {"rgb": rgb, "depth": depth}, profile
