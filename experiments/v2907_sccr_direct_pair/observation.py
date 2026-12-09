"""Join the SCCR feature assembler to a measured, shared causal sensor frame."""

import ast
from copy import deepcopy
from hashlib import sha256
import math
from pathlib import Path

import numpy as np

from experiments.manual_four_lane.sccr_stop_transition import digest
from experiments.v2907_sccr_direct_pair.stationary import validate_root


ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = ROOT / "experiments/v2176_sccr_common_plant_component/assemble.py"
PAIRED_PROOF = "equal_availability_v2907_pair"
UNITS = "virtual_steer_rad_and_wheel_rad_s"
FEATURES = {
    "core_lidar36_raw_m": (36, 5.),
    "rendered_depth24": (24, 1.),
    "phase6_lidar32": (32, 1.),
    "phase7_depth15": (15, 1.),
    "phase17_lidar32": (32, 1.),
    "phase17_depth15": (15, 1.),
}


def bind_assembler(expected_sha256):
    """Run the archived assembler with the declared two-method proof field."""
    raw = ORIGINAL.read_bytes()
    if sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Saved SCCR assembly source changed")
    tree = ast.parse(raw)
    build, = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "build"]
    field, = [node.slice for node in ast.walk(build)
              if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name)
              and node.value.id == "proof" and isinstance(node.slice, ast.Constant)
              and node.slice.value == "equal_availability_all_ten_methods"]
    field.value = PAIRED_PROOF
    namespace = {"__file__": str(ORIGINAL), "__name__": "v2907_sccr_assembly"}
    exec(compile(tree, str(ORIGINAL), "exec", dont_inherit=True), namespace)
    return namespace["build"]


def shared_frame(root, scan, blocks):
    """Accept public sensor data only, at the measured root and its sampling tick."""
    if set(scan) != {"native_tick", "time", "xy", "yaw", "ranges"} or set(blocks) != FEATURES.keys():
        raise ValueError("Shared sample has missing, extra or private fields")
    tick = root["native_tick"]
    validate_root(root, tick)
    # The shared lidar packet stores the measured yaw as float32.
    scan_yaw = scan["yaw"]
    expected_yaw = float(np.float32(root["body"][2]))
    if (tick < 0 or tick % 5 or scan["native_tick"] != tick or scan["time"] != root["sim_time"]
            or scan["xy"] != root["body"][:2]
            or type(scan_yaw) not in (int, float) or not math.isfinite(scan_yaw)
            or scan_yaw != expected_yaw):
        raise ValueError("Sensor sample and measured body are not at the same cause")
    measured = np.asarray(scan["ranges"], dtype=np.float32)
    if measured.shape != (32,) or not np.isfinite(measured).all() or ((measured < 0) | (measured > 3.)).any():
        raise ValueError("Invalid measured range sample")
    values = {}
    for name, (size, upper) in FEATURES.items():
        vector = np.asarray(blocks[name], dtype=np.float32)
        if vector.shape != (size,) or not np.isfinite(vector).all() or ((vector < 0) | (vector > upper)).any():
            raise ValueError(f"Invalid shared sensor block {name}")
        values[name] = vector.tolist()
    if (np.asarray(values["phase17_lidar32"], dtype=np.float32) * 3.).tobytes() != measured.tobytes():
        raise ValueError("SCCR normalized rays do not match the shared 32-ray sample")
    return {
        "native": tick,
        "sim_time": root["sim_time"],
        "body": root["body"].copy(),
        "scan": {"native_tick": tick, "time": scan["time"], "xy": scan["xy"].copy(),
                 "yaw": scan["yaw"], "ranges": measured.tolist()},
        "blocks": values,
    }


def packet(frame, goal_xy, body_path, cursor, previous, *, pair_sensor_qualified):
    """Add public route and the same-episode applied-action history for SCCR."""
    tick = frame["native"]
    commit = previous["commit"]
    if pair_sensor_qualified is not True:
        raise ValueError("The common sensor producer lacks its qualifying source receipt")
    if (previous["units"] != UNITS or not previous["episode_id"]
            or (tick == 0 and (commit is not None or previous["virtual_action"] != [0., 0.]))
            or (tick != 0 and (commit is None or commit["end_native"] != tick
                               or commit["origin_native"] != tick - 5
                               or commit["episode_id"] != previous["episode_id"]))):
        raise ValueError("Observation history does not bind the current measured tick")
    if type(cursor) is not int or not 0 <= cursor < len(body_path):
        raise ValueError("Waypoint cursor outside the fixed body-center route")
    return {
        "native": tick, "sim_time": frame["sim_time"], "body": frame["body"].copy(),
        "goal_xy": goal_xy.copy(), "path_world": deepcopy(body_path), "wp_index": cursor,
        "previous_body_command": previous["virtual_action"].copy(), **deepcopy(frame["blocks"]),
        "producer_proof": {"actual_fresh_sensor": True, "all_sensor_sources_qualified": True,
                           "no_hidden_actor_truth": True, "native": tick, PAIRED_PROOF: True,
                           "shared_frame_sha256": digest(frame), "previous_action_units": UNITS,
                           "previous_action_commit": deepcopy(commit), "episode_id": previous["episode_id"]},
    }
