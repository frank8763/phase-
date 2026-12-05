"""Qualify, execute and independently audit the fixed measured-root branch."""
import fcntl
import gzip
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2346_crossing_certified_refuge_branch"
PARENT = ROOT / "runs/v2299_visible_crossing_reference"
TASK = "visible_crossing_B"
REFERENCE = PARENT / TASK / "REFERENCE/drive"
DRIVE = OUT / TASK / "LONG-REFUGE/drive"
TICK, PULSE, STOP = 3900, 1600, 2200
NAME = "LONG-REFUGE"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


screen = load("phase_v2346_causal_screen", ROOT / "experiments/v2345_crossing_causal_refuge_screen/screen.py")


def read(path):
    return json.loads(path.read_text())


def scans(path):
    with gzip.open(path / "vehicle/SENSORS.json.gz", "rt") as stream:
        return json.load(stream)


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def certificate(gate, origin, clock):
    states, ctrl, legal = screen.predict(gate.setup, origin, PULSE)
    offsets = np.arange(len(states))*.01
    cells = np.asarray(gate.estimate["outer_state_cells"])
    lo, hi = screen.outer(cells, offsets, [], clock)["bounded_speed_acceleration"]
    static_m = float(screen.pose_values(gate.footprint, states[:, :3]).min()-.002)
    actor_m = float(screen.GEOMETRY.dynamic_lower(screen.motion_tracker, gate.footprint, states[:, :3], lo, hi).min()-.002)
    floor = screen.KERNEL.REQUIRED
    receipt = {"pulse_native": PULSE, "stop_native": STOP, "legal_and_settled": legal, "static_m": static_m,
               "actor_m": actor_m, "admitted": legal and min(static_m, actor_m) >= floor, "floor_m": floor,
               "rollout_state_sha256": screen.digest(states), "rollout_ctrl_sha256": screen.digest(ctrl),
               "lower_tube_sha256": screen.digest(lo), "upper_tube_sha256": screen.digest(hi)}
    return receipt, states, lo, hi


def qualify_saved(path):
    setup = read(path / "vehicle/SETUP.json")
    module = screen.ref
    gate = module.GATES["RP-CCR-AXIS"](setup)
    packets = scans(path)[:TICK//5+1]
    assert [scan["native_tick"] for scan in packets] == list(range(0, TICK+1, 5))
    for packet in packets:
        gate.observe(packet)
    actuator = module.BASE.Metadata.make(module.PRODUCTION.Adapter, gate.setup)
    commands = read(path / "vehicle/BODY_COMMANDS.json")
    with np.load(path / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
        ctrl = trace["ctrl"][:TICK, setup["actuator_ids"]]
        for ix, row in enumerate(commands[:TICK]):
            assert np.max(abs(actuator.compute(*row[1:])-ctrl[ix])) <= 1e-8, ix
        origin = module.origin_module.physical_origin(trace["qpos"][TICK-1], trace["qvel"][TICK-1], actuator)
    return certificate(gate, origin, packets[-1]["time"])


def preflight():
    prior = read(ROOT / "runs/v2345_crossing_causal_refuge_screen/drive/RESULT.json")["phases"]["pi_over_2"]
    row = next(entry for entry in prior if entry["native_tick"] == TICK)
    short, long = row["checks"]
    assert short["pulse_native"] == 100 and not short["forecast_variants"]["bounded_speed_acceleration"]["qualified"]
    assert long["pulse_native"] == PULSE and long["forecast_variants"]["bounded_speed_acceleration"]["qualified"]
    result, _, _, _ = qualify_saved(REFERENCE)
    assert result["admitted"]
    assert all(result[key] == long[key] for key in ("rollout_state_sha256", "rollout_ctrl_sha256"))
    assert abs(result["actor_m"] - long["forecast_variants"]["bounded_speed_acceleration"]["dynamic_m"]) <= 1e-12
    needed = ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz", "CONTACTS.json.gz")
    write(OUT / "PREFLIGHT.json", {"passed": True, "new_physical_steps": 0, "certificate": result,
          "source_sha256": {str((REFERENCE / "vehicle" / name).relative_to(ROOT)):
                             sha(REFERENCE / "vehicle" / name) for name in needed}})


def physical(proof):
    prefix = load("phase_v2346_original_prefix", ROOT / "experiments/v2305_crossing_brake/branch.py")
    pre = read(OUT / "PREFLIGHT.json")
    for path, expected in pre["source_sha256"].items():
        assert sha(ROOT / path) == expected
    assert pre["passed"]
    DRIVE.mkdir(parents=True, exist_ok=False)
    vehicle = None
    stage = "INITIALIZATION"
    try:
        task = read(PARENT / "TASKS.json")["tasks"][TASK]
        scene = prefix.bind_scene(task)
        vehicle = prefix.drive.pilot.create_vehicle(DRIVE, task)
        assert type(vehicle.actor) is scene.Actor
        setup = read(DRIVE / "vehicle/SETUP.json")
        assert setup["model_sha256"] == read(REFERENCE / "vehicle/SETUP.json")["model_sha256"]
        gate = screen.ref.GATES["RP-CCR-AXIS"](setup)
        with np.load(REFERENCE / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as old:
            assert np.array_equal(vehicle.initial, old["state"])
        commands = read(REFERENCE / "vehicle/BODY_COMMANDS.json")
        packets = scans(REFERENCE)
        contacts = prefix.read_gzip(REFERENCE / "vehicle/CONTACTS.json.gz")
        stage = "EXACT_REFERENCE_PREFIX"
        assert [list(item) for item in vehicle.contacts[0]] == contacts[0]
        with np.load(REFERENCE / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as data:
            frozen = {name: data[name][:TICK] for name in prefix.FIELDS + ("time",)}
        for native, row in enumerate(commands[:TICK]):
            if native % 5 == 0:
                packet = vehicle.scan()
                assert packet == packets[native//5], native
                gate.observe(packet)
            vehicle.step(row[1], row[2], row[5])
            assert all(np.array_equal(vehicle.rows[-1][key], arr[native]) for key, arr in frozen.items()), native
            assert [list(item) for item in vehicle.contacts[-1]] == contacts[native+1], native
            if vehicle.count % 500 == 0:
                prefix.drive.pilot.write(DRIVE / "PROGRESS.json", {"stage": stage, "native": vehicle.count})
        stage = "LIVE_CAUSAL_BRANCH_GATE"
        packet = vehicle.scan()
        assert vehicle.count == TICK and packet == packets[TICK//5]
        gate.observe(packet)
        origin = screen.ref.origin_module.physical_origin(vehicle.d.qpos, vehicle.d.qvel, vehicle.adapter)
        bound, _, _, _ = certificate(gate, origin, packet["time"])
        assert bound["admitted"] and bound == pre["certificate"]
        write(DRIVE / "BRANCH_CERTIFICATE.json", {"exact_oracle_reference_prefix": True,
              "prefix_native": TICK, "recorded_before_action": True, **bound})
        for step in range(1, PULSE+STOP+1):
            stage = "CERTIFIED_FORWARD" if step <= PULSE else "FULL_BRAKE"
            if step > 1 and (step-1) % 5 == 0:
                vehicle.scan()
            vehicle.step(screen.SPEED if step <= PULSE else 0., 0., False)
            if vehicle.count % 500 == 0:
                prefix.drive.pilot.write(DRIVE / "PROGRESS.json", {"stage": stage, "native": vehicle.count})
        terminal = vehicle.finish()
        stage = "EXACT_REPLAY_AND_INDEPENDENT_AUDIT"
        from qualify_capability import replay_capability
        write(DRIVE / "REPLAY.json", replay_capability(vehicle))
        write(DRIVE / "SOURCE_MANIFEST.json", {"remote_source_barrier": True, "commit": proof["commit"],
              "readback_sha256": sha(OUT / "SOURCE_READBACK.json"), "task": TASK})
        write(DRIVE / "CAPABILITY_SUMMARY.json", {"method": NAME, "actual_native": vehicle.count,
              "recorded_native": len(vehicle.rows), "normal_native": TICK+PULSE, "stop_native": STOP,
              "minimum_clearance_m": terminal["minimum_actual_clearance_m"], "bad_contacts": terminal["bad_contacts"],
              "live_sensor_packets": len(vehicle.sensor_rows), "solver_calls": 1})
        script = ROOT / "experiments/v2281_strong_common_comparison/independent_audit.py"
        subprocess.run([sys.executable, "-B", str(script), str(DRIVE), NAME], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "run.py"), "audit"], check=True)
        distance = math.dist(vehicle.body()[:2], task["goal_xy"])
        heading = abs(math.remainder(vehicle.body()[2]-task["goal_yaw"], math.tau))
        terminal.update(method=NAME, task=TASK, formal_task=False, new_branch_native=PULSE+STOP,
                        historical_prefix_native=TICK, normal_native=TICK+PULSE, stop_native=STOP,
                        full_stop_complete=True, goal_distance_m=distance, heading_error_rad=heading,
                        development_pose_arrival=distance <= .45 and heading <= .15 and terminal["final_translation_speed_m_s"] <= .03)
        write(DRIVE / "RESULT.json", terminal)
    except Exception as exc:
        if vehicle is not None and vehicle.rows and not (DRIVE / "vehicle/NATIVE_TRACE.npz").is_file():
            vehicle.finish()
        write(DRIVE / "FAILURE.json", {"stage": stage, "actual_native": 0 if vehicle is None else vehicle.count,
              "error_type": type(exc).__name__, "error": str(exc), "formal_task": False})
        raise


def audit():
    receipt, states, lo, hi = qualify_saved(DRIVE)
    assert receipt == read(OUT / "PREFLIGHT.json")["certificate"] and receipt["admitted"]
    assert scans(DRIVE)[:TICK//5+1] == scans(REFERENCE)[:TICK//5+1]
    for path in (DRIVE, REFERENCE):
        with gzip.open(path / "vehicle/CONTACTS.json.gz", "rt") as stream:
            value = json.load(stream)
        if path == DRIVE:
            assert len(value) == TICK+PULSE+STOP+1
            actual_contacts = value
        else:
            assert actual_contacts[:TICK+1] == value[:TICK+1]
    commands = read(DRIVE / "vehicle/BODY_COMMANDS.json")
    parent = read(REFERENCE / "vehicle/BODY_COMMANDS.json")
    assert all(a[1:] == b[1:] for a, b in zip(commands[:TICK], parent[:TICK], strict=True))
    assert len(commands) == TICK+PULSE+STOP
    assert all(row[1:3] == [screen.SPEED, 0.] and not row[5] for row in commands[TICK:TICK+PULSE])
    assert all(row[1:3] == [0., 0.] and not row[5] for row in commands[TICK+PULSE:])
    with np.load(DRIVE / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as new, np.load(
        REFERENCE / "vehicle/NATIVE_TRACE.npz", allow_pickle=False,
    ) as old:
        names = ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat", "time")
        assert all(np.array_equal(new[name][:TICK], old[name][:TICK]) for name in names)
        assert len(new["time"]) == TICK+PULSE+STOP
        q, v = new["qpos"][TICK-1:], new["qvel"][TICK-1:]
        yaw = np.arctan2(2*(q[:, 3]*q[:, 6]+q[:, 4]*q[:, 5]), 1-2*(q[:, 5]**2+q[:, 6]**2))
        difference = np.linalg.norm(q[:, :2]-states[:, :2], axis=1) + math.hypot(.44, .375)*abs(
            np.arctan2(np.sin(yaw-states[:, 2]), np.cos(yaw-states[:, 2])))
        truth = new["mocap_pos"][TICK-1:, 0, :2]
        excess = np.min(np.max(np.maximum(lo-truth[:, None, :], truth[:, None, :]-hi), axis=2), axis=1)
        coverage = max(0., float(excess.max()))
        reserve = min(receipt["static_m"], receipt["actor_m"]) - .15 - float(difference.max())
        min_actual = float(new["clearance"][TICK:].min())
        settled = bool(np.max(np.linalg.norm(v[-50:, :2], axis=1)) <= .03 and np.max(abs(v[-50:, 5])) <= .03)
        assert min_actual >= .15-1e-8 and float(new["self_margin"].min()) >= -1e-10
    assert coverage <= 1e-7 and reserve >= 0 and settled
    write(DRIVE / "BRANCH_AUDIT.json", {"passed": True, "prefix_exact_native": TICK, "forward_native": PULSE,
          "brake_native": STOP, "maximum_actor_excess_m": coverage, "minimum_actual_branch_m": min_actual,
          "remaining_realized_margin_m": reserve, "maximum_pose_envelope_error_m": float(difference.max()),
          "settled": settled, "truth_offline_only": True})


def main():
    assert os.sched_getaffinity(0) == {2}
    action, = sys.argv[1:]
    if action == "audit":
        audit()
        return
    proof = read(OUT / "SOURCE_READBACK.json")
    if action == "drive":
        proof = read(OUT / "DRIVE_READBACK.json")
    assert all(sha(ROOT / path) == expected for path, expected in proof["files"].items())
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if action == "preflight":
            preflight()
        else:
            assert action == "drive"
            physical(proof)


if __name__ == "__main__":
    main()
