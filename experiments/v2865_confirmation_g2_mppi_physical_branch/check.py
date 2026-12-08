"""Continue at the previously saved D101 root after exact prefix reconstruction."""

import gzip
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs" / HERE.name
FAILED = ROOT / "runs/v2862_confirmation_g2_d101_mppi/drive"
SAVED = ROOT / "runs/v2864_confirmation_g2_mppi_mount/drive"
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v2860_confirmation_g2_first_probe")]
from experiments.v2860_confirmation_g2_first_probe import check as entry
from plant import create

read, save = entry.inputs.read, entry.save
PREFIX = 2200
STOP = entry.STOP
METHOD = "V2852-D101-static-MPPI-qualified-continuation"


def compressed(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def match_prefix(vehicle, original):
    with np.load(original / "INITIAL_STATE.npz", allow_pickle=False) as reset:
        assert np.array_equal(vehicle.initial, reset["state"])
    with np.load(original / "NATIVE_TRACE.npz", allow_pickle=False) as old:
        assert all(np.array_equal([row[name] for row in vehicle.rows], old[name][:PREFIX]) for name in old.files)
    contacts = compressed(original / "CONTACTS.json.gz")[:PREFIX+1]
    assert json.loads(json.dumps(vehicle.contacts)) == contacts
    assert vehicle.sensor_rows == compressed(original / "SENSORS.json.gz")[:PREFIX//5+1]
    assert vehicle.count == PREFIX


def capture(drive, manifest):
    runner, driver, fixed, policy = entry.contracts()
    source = read(SAVED / "RESULT.json")
    assert source["saved_command_certified"] and source["original_loader_seed_verified"]
    original = FAILED / "vehicle"
    previous_setup = read(original / "SETUP.json")
    request = read(FAILED / "DECISION_INPUT.json")
    assert source["saved_input_sha256"] == entry.inputs.digest((FAILED / "DECISION_INPUT.json").read_bytes())
    registered, = [row for row in read(entry.inputs.DESIGN / "TASKS.json")["tasks"]
                   if row["task_id"] == "D101_static"]
    layout, = [row for row in read(entry.inputs.DESIGN / "REGISTRATION.json")["layouts"]
               if row["layout_id"] == "D101"]
    task = {**registered, **request["task"], "case_id": "WEST_EAST", "seed": registered["sensor_seed"],
            "start_xy": layout["start_xy"], "start_yaw": layout["start_yaw"]}
    sensor = entry.inputs.evaluator_inputs(layout, registered, "")["sensor"]
    vehicle = create(driver, drive, task, layout["known"], sensor)
    try:
        new_setup = read(vehicle.out / "SETUP.json")
        assert new_setup == previous_setup
        public = runner.worker.public_setup(new_setup)
        origin = fixed.live_origin(vehicle, vehicle.scan()["time"])
        prefix_proof, _ = entry.certify(runner, fixed, policy, public, origin, STOP)
        assert prefix_proof["admitted"] and prefix_proof == read(FAILED / "PREFIX_PROOF.json")["proof"]
        save(drive / "PREFIX_PROOF.json", {"origin": origin, "proof": prefix_proof})
        controls = read(original / "BODY_COMMANDS.json")[:PREFIX]
        assert len(controls) == PREFIX and all(row[1:3] == [0., 0.] and row[-1] is False for row in controls)
        entry.advance(vehicle, [row[1:3] for row in controls])
        match_prefix(vehicle, original)
        packet = vehicle.scan()
        origin = fixed.live_origin(vehicle, packet["time"])
        actual = {"public": public, "origin": origin, "task": request["task"], "packet": packet}
        assert entry.inputs.encode(actual) == (FAILED / "DECISION_INPUT.json").read_bytes()
        save(drive / "DECISION_INPUT.json", actual)
        save(drive / "RESTORED_ROOT.json", {"prefix_ticks": PREFIX, "prefix_exact": True,
             "input_sha256": source["saved_input_sha256"], "new_solver_calls": 0})
        brake_budget = entry.DecisionBudget()
        standby, _ = entry.certify(runner, fixed, policy, public, origin, STOP)
        assert standby["admitted"] and standby == read(FAILED / "STANDALONE_BRAKE.json")
        choice = source["reply"]["selected"]
        assert choice["decision_tick"] == vehicle.count and choice["motion_ticks"] == 2100
        assert choice["decision_root_sha256"] == entry.inputs.digest(entry.inputs.encode(origin))
        movement = choice["commands"]
        assert len(movement) == 2100
        proof, _ = entry.certify(runner, fixed, policy, public, origin, np.vstack((movement, STOP)))
        assert proof == choice["proof"] and proof["admitted"]
        authority = entry.BrakeAuthority.from_proof(decision_tick=vehicle.count, motion_ticks=len(movement),
            end_tick=choice["end_tick"], root_sha256=choice["decision_root_sha256"], proof=proof, dynamic=False)
        brake_budget.remaining()
        save(drive / "DECISION.json", {"source": str(SAVED.relative_to(ROOT)), "selected": choice,
             "proposal": source["reply"]["proposal"], "new_solver_calls": 0})
        entry.advance(vehicle, movement)
        assert authority.remaining(vehicle.count, authority.root_sha256) == PREFIX
        entry.advance(vehicle, STOP)
        stats = vehicle.finish()
        assert stats["actual_native"] == stats["fully_recorded_native"] == stats["root_guard_native_count"] == 6500
        assert stats["minimum_actual_clearance_m"] >= .15 and stats["bad_contacts"] == 0
        assert stats["final_translation_speed_m_s"] <= .03
        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
        assert replay["replay_native"] == vehicle.count
        save(drive / "REPLAY.json", replay)
        save(drive / "CAPABILITY_SUMMARY.json", {
            "method": METHOD, "actual_native": vehicle.count, "recorded_native": vehicle.count,
            "stop_native": PREFIX, "minimum_clearance_m": stats["minimum_actual_clearance_m"],
            "bad_contacts": stats["bad_contacts"], "live_sensor_packets": len(vehicle.sensor_rows), "solver_calls": 0,
        })
        save(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True, "commit": manifest["git"]["commit"]})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), METHOD], check=True)
        audit = ROOT / "experiments/v2861_confirmation_g2_d101_rpp/audit.py"
        subprocess.run([sys.executable, "-B", str(audit), str(drive)], check=True)
        save(drive / "RESULT.json", {"status": "ACTUAL_G2_ENTRY_CHECK_PASSED", "passed": True, "method": METHOD,
             "prefix_replay_ticks": PREFIX, "new_motion_ticks": len(movement), "stop_ticks": PREFIX,
             "vehicle_steps": vehicle.count, "replay_steps": replay["replay_native"],
             "maximum_exact_replay_error": 0., "minimum_actual_clearance_m": stats["minimum_actual_clearance_m"],
             "contact_count": 0, "formal_assignments": 0, "new_solver_calls": 0})
    finally:
        if vehicle.count and not hasattr(vehicle, "finished_summary"):
            vehicle.finish()


if __name__ == "__main__":
    entry.HERE = HERE
    entry.OUT = OUT
    entry.capture = capture
    entry.main()
