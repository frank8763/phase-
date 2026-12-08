"""Run a bounded dynamic capability on a frozen V2852 development fixture."""

import io
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v2860_confirmation_g2_first_probe")]
from experiments.v2860_confirmation_g2_first_probe import check as entry
from experiments.v2870_confirmation_g2_dynamic_inputs import plant
from experiments.v2870_confirmation_g2_dynamic_inputs.forecast import dynamic_proof, forecast, public_bounds

STATIC_CERTIFY = entry.certify
STOP_TICKS = entry.STOP_TICKS
read, save = entry.inputs.read, entry.save


def fixture(layout_id):
    design = entry.inputs.DESIGN
    layout, = [row for row in read(design / "REGISTRATION.json")["layouts"] if row["layout_id"] == layout_id]
    task, = [row for row in read(design / "TASKS.json")["tasks"] if row["task_id"] == f"{layout_id}_dynamic_A"]
    return layout, task


def checked_proof(runner, fixed, policy, public, origin, commands, bounds):
    static, poses = STATIC_CERTIFY(runner, fixed, policy, public, origin, commands)
    return dynamic_proof(runner, policy, public, static, poses, bounds), poses


def method_worker(layout, method, out):
    if method in ("RP-CCR", "RP-CCR-AXIS"):
        entry.work()
    elif method == "RPP":
        from experiments.v2861_confirmation_g2_d101_rpp import check as rpp

        rpp.OUT = out
        rpp.work()
    elif method == "DWA":
        from experiments.v2863_confirmation_g2_d101_dwa import check as dwa

        dwa.OUT = out
        dwa.work()
    elif method == "MPPI":
        from experiments.v2862_confirmation_g2_d101_mppi import check as mppi
        from experiments.v2864_confirmation_g2_mppi_mount import check as mount
        from experiments.v2855_confirmation_offline_runtime_adapters.mppi_seed import seed_row

        mount.HERE = HERE
        mppi.GRID = out / "INPUTS/drive/PUBLIC_STATIC_GRID.json"
        mppi.seed_row = lambda _: seed_row(layout)
        mppi.native_query = mount.mounted_query
        mppi.work()
    else:
        raise ValueError(f"Unregistered G2 method: {method}")


def worker(layout, method, out):
    envelope = json.load(sys.stdin)
    assert set(envelope) == {"request", "history"}
    request, history = envelope["request"], envelope["history"]
    assert set(request) == {"public", "origin", "task", "packet"}
    assert len(history) == STOP_TICKS // 5 + 1 and history[-1] == request["packet"]
    assert request["origin"]["native_tick"] == request["packet"]["native_tick"] == STOP_TICKS
    assert set(request["task"]) == {"path", "goal_xy", "goal_yaw"}
    runner, _, fixed, policy = entry.contracts()
    mode, bounds = forecast(runner, policy, request["public"], history, entry.DURATIONS[0] + STOP_TICKS,
                            axis_only=method == "RP-CCR-AXIS")
    fallback, _ = checked_proof(runner, fixed, policy, request["public"], request["origin"], entry.STOP, bounds)
    assert fallback["admitted"]

    def certify(runner, fixed, policy, public, origin, commands):
        return checked_proof(runner, fixed, policy, public, origin, commands, bounds)
    entry.certify = certify
    sys.stdin = io.StringIO(json.dumps(request))
    with io.StringIO() as output:
        stdout, sys.stdout = sys.stdout, output
        try:
            method_worker(layout, method, out)
        finally:
            sys.stdout = stdout
        result = json.loads(output.getvalue())
    result.update(forecast=mode, standalone=fallback, actor_boxes=[bound.tolist() for bound in bounds])
    print(json.dumps(result, allow_nan=False))


def still_stopped(vehicle):
    return (np.linalg.norm(vehicle.d.qvel[:2]) <= .003 and abs(vehicle.d.qvel[5]) <= .003
            and np.max(abs(vehicle.adapter.last[2:])) <= 1e-10)


def capture(drive, manifest, layout_id, method, here):
    runner, driver, fixed, policy = entry.contracts()
    layout, registered = fixture(layout_id)
    assert layout["split"] == "development" and method in registered["method_order"]
    method_id = f"V2852-{layout_id}-dynamic-A-{method}"
    design = entry.inputs.DESIGN
    sys.path.insert(0, str(design))
    from geometry import path_bytes, reference

    rear, _, _, _ = reference(layout)
    geometry, = [row for row in read(ROOT / "runs/v2852_confirmation_redesign/GEOMETRY.json")["layouts"]
                 if row["layout_id"] == layout_id]
    assert geometry["geometry_passed"]
    assert entry.inputs.digest(path_bytes(rear)) == geometry["reference"]["path_sha256"]
    task = {**registered, "case_id": "WEST_EAST", "seed": registered["sensor_seed"],
            **{key: layout[key] for key in ("start_xy", "goal_xy", "start_yaw", "goal_yaw")},
            "path": rear[:, :3].tolist()}
    binding = entry.inputs.evaluator_inputs(layout, registered, "")
    save(drive / "PUBLIC_MAP.json", layout["known"])
    vehicle = plant.create(driver, drive, task, layout["known"], binding["sensor"], binding["actor"])
    try:
        setup = read(vehicle.out / "SETUP.json")
        public = runner.worker.public_setup(setup)
        initial_packet = vehicle.scan()
        origin = fixed.live_origin(vehicle, initial_packet["time"])
        bounds = public_bounds(public, STOP_TICKS)
        start_proof, _ = checked_proof(runner, fixed, policy, public, origin, entry.STOP, bounds)
        save(drive / "PREFIX_PROOF.json", {"origin": origin, "proof": start_proof})
        assert start_proof["admitted"] and vehicle.count == 0
        entry.advance(vehicle, entry.STOP)
        assert vehicle.count == STOP_TICKS and still_stopped(vehicle)
        timer = entry.DecisionBudget()
        packet = vehicle.scan()
        origin = fixed.live_origin(vehicle, packet["time"])
        root = entry.inputs.digest(entry.inputs.encode(origin))
        request = {"public": public, "origin": origin, "task": {field: task[field] for field in
                   ("path", "goal_xy", "goal_yaw")}, "packet": packet}
        save(drive / "DECISION_INPUT.json", request)
        # A public-strip brake remains valid even if the decision worker times out.
        broad = public_bounds(public, STOP_TICKS)
        fallback, _ = checked_proof(runner, fixed, policy, public, origin, entry.STOP, broad)
        backup = entry.BrakeAuthority.from_proof(decision_tick=vehicle.count, motion_ticks=0,
            end_tick=vehicle.count + STOP_TICKS, root_sha256=root, proof=fallback, dynamic=True)
        save(drive / "STANDALONE_BRAKE.json", fallback)
        try:
            reply = json.loads(timer.worker([sys.executable, "-B", str(here / "check.py"), "worker"],
                               data=entry.inputs.encode({"request": request, "history": vehicle.sensor_rows})))
        except (entry.DecisionTimeout, subprocess.CalledProcessError, ValueError) as error:
            reply = {"selected": None, "error": type(error).__name__,
                     "detail": (getattr(error, "stderr", None) or b"").decode(errors="replace")[-5000:]}
        answer = entry.finish_decision(timer, reply["selected"], backup, vehicle.count, root, root, dynamic=True)
        save(drive / "DECISION.json", dict(reply, disposition=answer["action"]))
        movement = answer["reply"]["commands"] if answer["action"] == "candidate" else []
        entry.advance(vehicle, movement)
        authority = answer.get("brake", backup)
        assert authority.remaining(vehicle.count, authority.root_sha256) == STOP_TICKS
        entry.advance(vehicle, entry.STOP)
        stats = vehicle.finish()
        assert still_stopped(vehicle)
        assert stats["actual_native"] == stats["fully_recorded_native"] == stats["root_guard_native_count"]
        assert stats["minimum_actual_clearance_m"] >= .15 and stats["bad_contacts"] == 0
        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == vehicle.count
        assert replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
        save(drive / "REPLAY.json", replay)
        save(drive / "CAPABILITY_SUMMARY.json", {
            "method": method_id, "actual_native": vehicle.count, "recorded_native": vehicle.count,
            "stop_native": STOP_TICKS, "minimum_clearance_m": stats["minimum_actual_clearance_m"],
            "bad_contacts": stats["bad_contacts"], "live_sensor_packets": len(vehicle.sensor_rows),
            "solver_calls": int("proposal" in reply),
        })
        save(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True, "commit": manifest["git"]["commit"]})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), method_id], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive)], check=True)
        save(drive / "RESULT.json", {
            "status": "ACTUAL_G2_ENTRY_CHECK_PASSED" if movement else "METHOD_CAPABILITY_NOT_PASSED",
            "passed": bool(movement), "method": method_id, "motion_ticks": len(movement),
            "stop_ticks": STOP_TICKS, "vehicle_steps": vehicle.count, "replay_steps": replay["replay_native"],
            "minimum_actual_clearance_m": stats["minimum_actual_clearance_m"], "contact_count": stats["bad_contacts"],
            "maximum_exact_replay_error": 0., "forecast": reply.get("forecast"), "formal_assignments": 0,
        })
    finally:
        if vehicle.count and not hasattr(vehicle, "finished_summary"):
            vehicle.finish()


def main(here, layout, method):
    out = ROOT / "runs" / here.name
    if sys.argv[1:] == ["worker"]:
        worker(layout, method, out)
    else:
        entry.OUT = out
        entry.capture = lambda drive, manifest: capture(drive, manifest, layout, method, here)
        entry.main()
