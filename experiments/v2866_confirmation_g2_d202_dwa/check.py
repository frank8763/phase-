"""Qualify the pinned forward DWA entry on the frozen D202 curved fixture."""

import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs" / HERE.name
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v2860_confirmation_g2_first_probe")]
from experiments.v2860_confirmation_g2_first_probe import check as entry
from experiments.v2863_confirmation_g2_d101_dwa import check as dwa
from plant import create

METHOD = "V2852-D202-static-DWA"
WORKER = HERE / "check.py"
AUDIT = HERE / "audit.py"
STOP = entry.STOP
TICKS = entry.STOP_TICKS
read, save = entry.inputs.read, entry.save


def capture(drive, manifest):
    runner, driver, fixed, policy = entry.contracts()
    design = entry.inputs.DESIGN
    registered, = [row for row in read(design / "TASKS.json")["tasks"] if row["task_id"] == "D202_static"]
    layout, = [row for row in read(design / "REGISTRATION.json")["layouts"] if row["layout_id"] == "D202"]
    assert registered["method_order"][0] == "DWA" and registered["actor_phase_rad"] is None
    sys.path.insert(0, str(design))
    from geometry import path_bytes, reference

    rear, _, _, _ = reference(layout)
    geometry, = [row for row in read(ROOT / "runs/v2852_confirmation_redesign/GEOMETRY.json")["layouts"]
                 if row["layout_id"] == "D202"]
    assert geometry["geometry_passed"] and entry.inputs.digest(path_bytes(rear)) == geometry["reference"]["path_sha256"]
    task = {**registered, "case_id": "WEST_EAST", "seed": registered["sensor_seed"],
            **{key: layout[key] for key in ("start_xy", "goal_xy", "start_yaw", "goal_yaw")},
            "path": rear[:, :3].tolist()}
    sensor = entry.inputs.evaluator_inputs(layout, registered, "")["sensor"]
    vehicle = create(driver, drive, task, layout["known"], sensor)
    try:
        public = runner.worker.public_setup(read(vehicle.out / "SETUP.json"))
        origin = fixed.live_origin(vehicle, vehicle.scan()["time"])
        start_proof, _ = entry.certify(runner, fixed, policy, public, origin, STOP)
        assert start_proof["admitted"] and vehicle.count == 0
        save(drive / "PREFIX_PROOF.json", {"origin": origin, "proof": start_proof})
        entry.advance(vehicle, STOP)
        assert vehicle.count == TICKS and np.linalg.norm(vehicle.d.qvel[:2]) <= .003
        packet = vehicle.scan()
        origin = fixed.live_origin(vehicle, packet["time"])
        key = entry.inputs.digest(entry.inputs.encode(origin))
        fallback, _ = entry.certify(runner, fixed, policy, public, origin, STOP)
        backup = entry.BrakeAuthority.from_proof(decision_tick=vehicle.count, motion_ticks=0,
            end_tick=vehicle.count+TICKS, root_sha256=key, proof=fallback, dynamic=False)
        save(drive / "STANDALONE_BRAKE.json", fallback)
        query = {"public": public, "origin": origin, "task": {
            field: task[field] for field in ("path", "goal_xy", "goal_yaw")}, "packet": packet}
        save(drive / "DECISION_INPUT.json", query)
        timer = entry.DecisionBudget()
        try:
            reply = json.loads(timer.worker([sys.executable, "-B", str(WORKER), "worker"],
                                           data=entry.inputs.encode(query)))
        except (entry.DecisionTimeout, subprocess.CalledProcessError, ValueError) as error:
            reply = {"selected": None, "error": type(error).__name__,
                     "detail": (getattr(error, "stderr", None) or b"").decode(errors="replace")[-4500:]}
        answer = entry.finish_decision(timer, reply["selected"], backup, vehicle.count, key, key, dynamic=False)
        save(drive / "DECISION.json", dict(reply, disposition=answer["action"]))
        movement = answer["reply"]["commands"] if answer["action"] == "candidate" else []
        authority = answer.get("brake", backup)
        entry.advance(vehicle, movement)
        assert authority.remaining(vehicle.count, authority.root_sha256) == TICKS
        entry.advance(vehicle, STOP)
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
            "stop_native": TICKS, "minimum_clearance_m": stats["minimum_actual_clearance_m"],
            "bad_contacts": stats["bad_contacts"], "live_sensor_packets": len(vehicle.sensor_rows),
            "solver_attempts": 1, "solver_calls": 1 if "proposal" in reply else None,
        })
        save(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True, "commit": manifest["git"]["commit"]})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), METHOD], check=True)
        subprocess.run([sys.executable, "-B", str(AUDIT), str(drive)], check=True)
        save(drive / "RESULT.json", {
            "status": "ACTUAL_G2_ENTRY_CHECK_PASSED" if movement else "METHOD_CAPABILITY_NOT_PASSED",
            "passed": bool(movement), "method": METHOD, "motion_ticks": len(movement), "stop_ticks": TICKS,
            "vehicle_steps": vehicle.count, "replay_steps": replay["replay_native"],
            "maximum_exact_replay_error": 0., "minimum_actual_clearance_m": stats["minimum_actual_clearance_m"],
            "contact_count": stats["bad_contacts"], "formal_assignments": 0,
        })
    finally:
        if vehicle.count and not hasattr(vehicle, "finished_summary"):
            vehicle.finish()


if __name__ == "__main__":
    if sys.argv[1:] == ["worker"]:
        dwa.OUT = OUT
        dwa.work()
    else:
        entry.HERE = HERE
        entry.OUT = OUT
        entry.capture = capture
        entry.main()
