"""Evaluate continuous actor clearance at two fixed recorded poses."""
import hashlib
import json
import math
import os
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
OUT = RUNS / Path(__file__).parent.name
V2813 = RUNS / "v2813_staggered_common_delay_references"
V2822 = RUNS / "v2822_staggered_native_screen_entry_recovery"
LAYOUT = "north_staggered_opening_negative_offset"
ROOTS = {"positive": 10520, "negative": 10490}
HALF = np.asarray([.44, .375])
PREDICTION_FLOOR = .24353421020226934


def read(path):
    return json.loads(path.read_bytes())


def signed_clearance(x, y, pose, radius):
    dx, dy = x - pose[0], y - pose[1]
    c, s = math.cos(pose[2]), math.sin(pose[2])
    excess = np.abs(np.column_stack((dx*c + dy*s, -dx*s + dy*c))) - HALF
    outside = np.linalg.norm(np.maximum(excess, 0.), axis=1)
    inside = np.minimum(excess.max(axis=1), 0.)
    return outside + inside - radius


def interval(actor, begin, end):
    omega, phase = actor["omega_rad_s"], actor["phase_rad"]
    low, high = omega*begin + phase, omega*end + phase
    first = math.ceil((low-math.pi/2.)/math.pi)
    last = math.floor((high-math.pi/2.)/math.pi)
    values = [math.sin(low), math.sin(high), *[(-1.)**i for i in range(first, last+1)]]
    anchor, amplitude = actor["anchor_xy"][0], actor["amplitude_m"]
    return anchor + amplitude*min(values), anchor + amplitude*max(values)


def continuous_bound(x_range, actor, pose):
    x = np.linspace(*x_range, 4097)
    distances = signed_clearance(x, actor["anchor_xy"][1], pose, actor["radius_m"])
    sample_minimum = float(distances.min())
    padding = float((x[-1] - x[0]) / (2 * (len(x) - 1))) + 1e-12
    return {"actor_x_interval_m": x_range, "sample_minimum_m": sample_minimum,
            "continuous_lower_m": sample_minimum - padding, "discretization_allowance_m": padding}


def evaluate(phase, tick):
    drive = V2813 / f"{LAYOUT}_{phase}_axis_limit" / "drive"
    tape = drive / "vehicle"
    actor = read(tape / "SETUP.json")["actor"]
    assert actor["axis_xy"] == [1., 0.] and actor["radius_m"] == .1 and actor["omega_rad_s"] > 0.
    with np.load(tape / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
        time = trace["time"]
        assert len(time) == tick
        centers = trace["mocap_pos"][:, actor["mocap_id"], :2]
        x = actor["anchor_xy"][0] + actor["amplitude_m"] * np.sin(actor["omega_rad_s"]*time + actor["phase_rad"])
        assert np.max(abs(x - centers[:, 0])) <= 1e-8
        assert np.max(abs(actor["anchor_xy"][1] - centers[:, 1])) <= 1e-8
        q = trace["qpos"][-1]
        yaw = math.atan2(2*(q[3]*q[6] + q[4]*q[5]), 1-2*(q[5]**2 + q[6]**2))
        pose, epoch = [*q[:2], yaw], float(time[-1])
    stop = read(V2822 / phase / "drive/RESULT.json")["root"]
    assert stop["root_native"] == tick
    brakes = stop["standalone_brakes"]
    assert set(brakes) == {"axis_cells", "periodic_history"}
    assert all(v["predicted_steps"] == 2200 and not v["admitted"] for v in brakes.values())
    anchor, amplitude = actor["anchor_xy"][0], actor["amplitude_m"]
    return {"native_tick": tick, "epoch_s": epoch, "recorded_pose": pose,
            "causal_brake_actor_lower_m": {k: v["actor_lower_m"] for k, v in brakes.items()},
            "next_22_s_fixed_pose": continuous_bound(interval(actor, epoch, epoch+22.), actor, pose),
            "full_sweep_fixed_pose": continuous_bound((anchor-amplitude, anchor+amplitude), actor, pose)}


def main():
    assert os.sched_getaffinity(0) == {4}
    bound = read(OUT / "INPUT_READBACK.json")
    for path, sha256 in bound["files"].items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha256, path
    assert all(math.isclose(float(signed_clearance(np.array([x]), 0., [0., 0., 0.], 0.)[0]), expected)
               for x, expected in ((0., -.375), (.44, 0.), (1.44, 1.)))
    result = {"phases": {phase: evaluate(phase, tick) for phase, tick in ROOTS.items()},
              "physical_floor_m": .15, "prediction_floor_m": PREDICTION_FLOOR,
              "evaluation_only": True, "new_vehicle_steps": 0, "new_policy_predictions": 0,
              "new_solver_calls": 0, "new_navigation_assignments": 0}
    drive = OUT / "drive"
    drive.mkdir()
    with (drive / "RESULT.json").open("x") as stream:
        json.dump(result, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
