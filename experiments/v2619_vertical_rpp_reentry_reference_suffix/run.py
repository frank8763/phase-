"""Test a full tracked forward suffix without generating any new range packets."""
import hashlib
import math
import os
import sys

import numpy as np

from dispatch import CAP, DURATIONS, EXP, FIRST, GEOMETRY, OUT, PARENT, ROOT, ROOT_NATIVE, STOP, load


def screen(worker, modules):
    driver, dense, fixed, _ = modules
    read, committed = worker.read, worker.committed
    drive = PARENT / "rebuilt/drive"
    folder = drive / "vehicle"
    setup = read(folder / "SETUP.json")
    public = worker.public_setup(setup)
    vehicle, trace, _, packets, commands, _ = worker.prefix.recorded_vehicle(folder, setup, dense)
    assert len(commands) == ROOT_NATIVE and read(drive / "RESULT.json")["passed"]
    for command in commands:
        if vehicle.count % 5 == 0:
            vehicle.scan()
        vehicle.step(command[1], command[2], command[5])
    observation = vehicle.scan()
    assert observation == packets[-1] and observation["time"] == trace["time"][-1]
    assert vehicle.maximum_ctrl_error == 0.
    assert np.linalg.norm(trace["qvel"][-50:, :2], axis=1).max() <= .03

    expected = read(FIRST / "drive/RESULT.json")["routes"]["rebuilt"]
    task = read(GEOMETRY / "drive/RESULT.json")["forward_search"]["task"]
    distance = math.dist(vehicle.body()[:2], task["goal_xy"])
    assert abs(distance - expected["root_goal_distance_m"]) <= 1e-10

    import policy

    tracker = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    _, history, fault = committed.control.geometry_screen.phase_history(tracker, vehicle.sensor_rows)
    assert fault is None
    epoch = observation["time"]
    ages = np.arange(CAP + STOP + 1) * committed.shared.DT
    envelopes = committed.shared.hull(tracker, history, epoch, ages, worker.periodic, policy.union_belief)
    lower, upper = envelopes[expected["envelope"]]
    root = fixed.live_origin(vehicle, epoch)
    field = policy.Gate(public).footprint
    brake, _ = committed.zero_proof(fixed.ProductionGate(public), policy, field, root,
                                    (lower[:STOP + 1], upper[:STOP + 1]))
    assert brake == expected["standalone_brake"] and brake["admitted"]

    def measure(requests):
        width = len(requests) + 1
        proof, _, states = committed.sequence_proof(
            fixed, worker.exact, public, policy, field, root, (lower[:width], upper[:width]), requests)
        terminal = states[-1]
        remaining = math.dist(terminal[:2], task["goal_xy"])
        angle = abs(math.remainder(terminal[2] - task["goal_yaw"], math.tau))
        return {"proof": proof, "remaining_m": remaining, "progress_m": distance - remaining,
                "heading_error_rad": angle, "terminal_speed_m_s": float(np.linalg.norm(terminal[3:5])),
                "requests_sha256": committed.digest(requests)}

    stop = np.zeros((STOP, 2))
    original_command = expected["query"]["command"]
    native = measure(np.vstack((np.broadcast_to(original_command, (400, 2)), stop)))
    assert native["proof"] == expected["horizons"]["400"]["proof"] and not native["proof"]["admitted"]

    initial = fixed.rpccr_pose.initial(root)
    initial["state"][4] = root["lateral_m_s"]
    _, _, _, requests, normal = committed.control.route(
        fixed, worker.exact, public, initial, driver, task, range(CAP + STOP), "reference")
    modeled = np.asarray(requests)
    lengths = sorted({length for length in DURATIONS if length <= normal} | {normal})
    results = {str(length): measure(np.vstack((modeled[:length], stop))) for length in lengths if length > 0}

    # Truth is evaluator-only and appears after every modeled admission.
    truth = worker.exact.actor_at(setup["actor"], epoch + ages)
    gap = np.maximum(0., np.maximum(lower - truth, truth - upper)).max(axis=1)
    for length, result in results.items():
        result["actor_coverage_gap_m"] = float(gap[:int(length) + STOP + 1].max())
        result["modeled_strict_terminal"] = bool(result["proof"]["admitted"] and
            result["actor_coverage_gap_m"] <= 1e-7 and result["remaining_m"] <= .45 and
            result["heading_error_rad"] <= .15 and result["terminal_speed_m_s"] <= .03)
    return {
        "completed": True, "root_native": vehicle.count, "root_goal_distance_m": distance,
        "native_400_rejected": native, "standalone_brake": brake, "nominal_normal_native": normal,
        "shared_reference_horizons": results, "actor_coverage_gap_m": float(gap.max()),
        "physical_authority": False, "new_physical_steps": 0, "new_formal_assignments": 0,
    }


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    common = load(EXP / "v2604_vertical_stopped_native_continuation/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        worker = common.bind_worker()
        result = screen(worker, worker.committed.reference.modules())
        output = OUT / "drive/RESULT.json"
        output.parent.mkdir()
        base.record.save(output, base.record.transport.encoded(result))


if __name__ == "__main__":
    main()
