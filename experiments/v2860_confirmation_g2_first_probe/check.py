"""Exercise the first registered RP-CCR capability at the D101 static root."""

from contextlib import ExitStack
import fcntl
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
OUT = ROOT / "runs" / HERE.name
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2855_confirmation_offline_runtime_adapters.budget import (
    BrakeAuthority, DecisionBudget, DecisionTimeout, PREDICTION_FLOOR_M, STOP_TICKS, finish_decision,
)
from plant import create

METHOD = "V2852-D101-static-RP-CCR"
DURATIONS = (2100, 1600, 800, 400, 160, 80, 5)
STOP = np.zeros((STOP_TICKS, 2))


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bind(folder):
    source = EXP / folder
    sys.modules["dispatch"] = load(source / "dispatch.py", f"g2_{folder}_inputs")
    return load(source / "run.py", f"g2_{folder}")


def contracts():
    runner = bind("v2637_staggered_signed_reference_physical")
    driver, _, fixed, _ = runner.committed.reference.modules()
    sys.path.insert(0, str(driver.OLD))
    import policy

    assert runner.committed.FLOOR == PREDICTION_FLOOR_M
    return runner, driver, fixed, policy


def save(path, value):
    with path.open("xb") as stream:
        stream.write(inputs.encode(value))


def certify(runner, fixed, policy, public, origin, commands):
    initial = fixed.rpccr_pose.initial(origin)
    initial["state"][4] = origin["lateral_m_s"]
    predictor = runner.committed.control.predictor(fixed, runner.worker.exact, public, initial)
    proof, poses = runner.certify(predictor, commands, 1, policy.Gate(public).footprint, policy, public)
    return dict(proof, native=origin["native_tick"], predicted_steps=len(commands)), poses


def work():
    runner, driver, fixed, policy = contracts()
    entry = bind("v2669_vertical_rpccr_production_entry")
    r = json.load(sys.stdin)
    assert set(r) == {"public", "origin", "task", "packet"} and set(r["packet"]) == {
        "native_tick", "time", "xy", "yaw", "ranges",
    }
    assert "actor" not in r["public"] and r["origin"]["native_tick"] == r["packet"]["native_tick"]
    origin, public, task = r["origin"], r["public"], r["task"]
    production = entry.library(entry.PROPOSER)
    initial = fixed.rpccr_pose.initial(origin)
    initial["state"][4] = origin["lateral_m_s"]
    state = np.ascontiguousarray(initial["state"], dtype=np.float64)
    memory = np.r_[initial["last_ctrl"], initial["integral"]]
    import rpccr_planner

    p = rpccr_planner.PARAMETERS
    params = np.asarray([p["gain_a"], p["steering_rate_b"], *p["steering_discrete"],
                         *p["speed_discrete"], *p["lateral_discrete"], p["curvature_speed_coefficient"]])
    proposal = entry.propose(production, public, task, origin, state, memory,
                             np.asarray(public["limits"]), np.asarray(public["slew_per_second"]), params)
    targets = np.linspace(-math.atan(.6 / 1.32), math.atan(.6 / 1.32), 5)
    prefix = []
    for action, length, _ in proposal["actions"]:
        if action >= 5:
            break
        assert 0 <= action < len(targets) and length > 0
        take = min(length, DURATIONS[0] - len(prefix))
        prefix.extend([(.08, .08 * math.tan(targets[action]) / .6)] * take)
        if len(prefix) == DURATIONS[0]:
            break
    output = {"proposal": proposal, "certificates": [], "selected": None}
    if proposal["code"] in (0, 4):
        for length in DURATIONS:
            if length > len(prefix):
                continue
            commands = prefix[:length]
            proof, poses = certify(runner, fixed, policy, public, origin, np.vstack((commands, STOP)))
            progress = math.dist(origin["body"][:2], task["goal_xy"]) - math.dist(poses[-1, :2], task["goal_xy"])
            output["certificates"].append({"motion_ticks": length, "progress_m": progress, "proof": proof})
            if proof["admitted"] and progress >= .005:
                output["selected"] = {"decision_tick": origin["native_tick"],
                                      "decision_root_sha256": inputs.digest(inputs.encode(origin)),
                                      "motion_ticks": length, "end_tick": origin["native_tick"] + length + STOP_TICKS,
                                      "proof": proof, "commands": commands}
                break
    print(json.dumps(output, allow_nan=False))


def advance(vehicle, commands):
    for speed, yaw_rate in commands:
        if vehicle.count % 5 == 0:
            vehicle.scan()
        vehicle.step(float(speed), float(yaw_rate), False)
    if vehicle.count % 5 == 0:
        vehicle.scan()


def capture(drive, manifest):
    runner, driver, fixed, policy = contracts()
    layouts = inputs.read(inputs.DESIGN / "REGISTRATION.json")["layouts"]
    layout, = [row for row in layouts if row["layout_id"] == "D101"]
    task_rows = inputs.read(inputs.DESIGN / "TASKS.json")["tasks"]
    registered, = [row for row in task_rows if row["task_id"] == "D101_static"]
    assert registered["method_order"][0] == "RP-CCR" and registered["actor_phase_rad"] is None
    sys.path.insert(0, str(inputs.DESIGN))
    from geometry import path_bytes, reference

    rear, _, _, _ = reference(layout)
    screened = inputs.read(ROOT / "runs/v2852_confirmation_redesign/GEOMETRY.json")
    witness, = [row for row in screened["layouts"] if row["layout_id"] == "D101"]
    assert inputs.digest(path_bytes(rear)) == witness["reference"]["path_sha256"]
    task = {**registered, "case_id": "WEST_EAST", "seed": registered["sensor_seed"],
            "start_xy": layout["start_xy"], "goal_xy": layout["goal_xy"],
            "start_yaw": layout["start_yaw"], "goal_yaw": layout["goal_yaw"],
            "path": rear[:, :3].tolist()}
    sensor = inputs.evaluator_inputs(layout, registered, "")["sensor"]
    vehicle = create(driver, drive, task, layout["known"], sensor)
    try:
        setup = inputs.read(vehicle.out / "SETUP.json")
        public = runner.worker.public_setup(setup)
        assert setup["actor"] is None and vehicle.count == vehicle.d.time == 0
        root = fixed.live_origin(vehicle, vehicle.scan()["time"])
        proof, _ = certify(runner, fixed, policy, public, root, STOP)
        assert proof["admitted"] and proof["static_lower_m"] >= PREDICTION_FLOOR_M
        save(drive / "PREFIX_PROOF.json", {"origin": root, "proof": proof})
        advance(vehicle, STOP)
        assert vehicle.count == STOP_TICKS and np.linalg.norm(vehicle.d.qvel[:2]) <= .003
        packet = vehicle.scan()
        origin = fixed.live_origin(vehicle, packet["time"])
        root_sha = inputs.digest(inputs.encode(origin))
        fallback, _ = certify(runner, fixed, policy, public, origin, STOP)
        backup = BrakeAuthority.from_proof(decision_tick=vehicle.count, motion_ticks=0,
                                          end_tick=vehicle.count + STOP_TICKS, root_sha256=root_sha,
                                          proof=fallback, dynamic=False)
        request = {"public": public, "origin": origin, "task": {
            "path": task["path"], "goal_xy": task["goal_xy"], "goal_yaw": task["goal_yaw"],
        }, "packet": packet}
        save(drive / "DECISION_INPUT.json", request)
        save(drive / "STANDALONE_BRAKE.json", fallback)
        start = time.monotonic()
        deadline = DecisionBudget()
        try:
            reply = json.loads(deadline.worker([sys.executable, "-B", str(HERE / "check.py"), "worker"],
                                              data=inputs.encode(request)))
        except (DecisionTimeout, subprocess.CalledProcessError, ValueError) as error:
            reply = {"selected": None, "error": type(error).__name__,
                     "detail": getattr(error, "stderr", b"").decode(errors="replace")[-4500:]}
        decision = finish_decision(deadline, reply["selected"], backup, vehicle.count, root_sha,
                                   root_sha, dynamic=False)
        save(drive / "DECISION.json", dict(reply, disposition=decision["action"], elapsed_s=time.monotonic()-start))
        motion = decision["reply"]["commands"] if decision["action"] == "candidate" else []
        authority = decision.get("brake", backup)
        advance(vehicle, motion)
        assert authority.remaining(vehicle.count, authority.root_sha256) == STOP_TICKS
        advance(vehicle, STOP)
        stats = vehicle.finish()
        assert stats["actual_native"] == stats["fully_recorded_native"] == stats["root_guard_native_count"]
        assert stats["minimum_actual_clearance_m"] >= .15 and stats["bad_contacts"] == 0
        assert stats["final_translation_speed_m_s"] <= .03
        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
        assert replay["replay_native"] == vehicle.count
        save(drive / "REPLAY.json", replay)
        save(drive / "CAPABILITY_SUMMARY.json", {
            "method": METHOD, "actual_native": vehicle.count, "recorded_native": vehicle.count,
            "stop_native": STOP_TICKS, "minimum_clearance_m": stats["minimum_actual_clearance_m"],
            "bad_contacts": stats["bad_contacts"], "live_sensor_packets": len(vehicle.sensor_rows),
            "solver_attempts": 1, "solver_calls": 1 if "proposal" in reply else None,
        })
        save(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True, "commit": manifest["git"]["commit"]})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), METHOD], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive)], check=True)
        passed = bool(motion)
        result = {"status": "ACTUAL_G2_ENTRY_CHECK_PASSED" if passed else "METHOD_CAPABILITY_NOT_PASSED",
                  "method": METHOD, "passed": passed, "vehicle_steps": vehicle.count,
                  "motion_ticks": len(motion), "stop_ticks": STOP_TICKS,
                  "minimum_actual_clearance_m": stats["minimum_actual_clearance_m"],
                  "contact_count": stats["bad_contacts"], "replay_steps": replay["replay_native"],
                  "maximum_exact_replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"], "formal_assignments": 0}
        save(drive / "RESULT.json", result)
    finally:
        if vehicle.count and not hasattr(vehicle, "finished_summary"):
            vehicle.finish()


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    with ExitStack() as stack:
        for name in ("v1643_formal_parent_metadata/OWNER.lock", "v648_static_unknown/execution.lock"):
            lock = stack.enter_context((ROOT / "runs" / name).open("rb"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        source = inputs.read(OUT / "SOURCE_READBACK.json")
        for name, value in source["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == value, name
        drive = OUT / "drive"
        drive.mkdir()
        try:
            capture(drive, source)
        except Exception as error:
            save(drive / "FAILURE.json", {"type": type(error).__name__, "error": str(error), "formal_assignments": 0})
            raise


if __name__ == "__main__":
    if sys.argv[1:] == ["worker"]:
        work()
    else:
        main()
