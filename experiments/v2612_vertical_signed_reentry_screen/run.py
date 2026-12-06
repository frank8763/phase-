"""Test the recorded RPP stop with a fixed, analytical reverse command bank."""
import hashlib
import itertools
import math
import os
import sys

import numpy as np

from dispatch import CURVATURES, DIAGNOSTIC, DISTANCES, EXP, GEOMETRY, OUT, ROOT, ROOT_DRIVE, SPEEDS, load


def screen(worker, modules):
    _, dense, fixed, _ = modules
    folder = ROOT_DRIVE / "vehicle"
    setup = worker.read(folder / "SETUP.json")
    public = worker.public_setup(setup)
    vehicle, trace, _, packets, commands, _ = worker.prefix.recorded_vehicle(folder, setup, dense)
    previous = worker.read(ROOT_DRIVE / "RESULT.json")
    stop = previous["stop_native"]
    assert len(commands) == previous["physical_steps"] == 15515 and stop == 2200
    for command in commands:
        if vehicle.count % 5 == 0:
            vehicle.scan()
        vehicle.step(command[1], command[2], command[5])
    packet = vehicle.scan()
    assert packet == packets[-1] and packet["time"] == trace["time"][-1]
    assert vehicle.maximum_ctrl_error == 0.
    assert np.linalg.norm(trace["qvel"][-50:, :2], axis=1).max() <= .03
    assert abs(trace["qvel"][-50:, 5]).max() <= .03

    import policy

    committed = worker.committed
    shared = committed.shared
    geometry = worker.read(GEOMETRY / "drive/RESULT.json")
    chosen = geometry["chosen_signed_route"]
    np.testing.assert_allclose(vehicle.body()[:3], geometry["measured_body"], rtol=0., atol=1e-12)
    join = np.asarray(chosen["rear_axle_poses"][chosen["reverse_pose_count"] - 1])
    tracker = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    _, history, fault = committed.control.geometry_screen.phase_history(tracker, vehicle.sensor_rows)
    assert fault is None
    epoch = packet["time"]
    ages = np.arange(1600 + stop + 1) * shared.DT
    envelopes = shared.hull(tracker, history, epoch, ages, worker.periodic, policy.union_belief)
    lower, upper = envelopes["periodic_history"]
    assert lower.shape == upper.shape == (len(ages), 2)

    root = fixed.live_origin(vehicle, epoch)
    field = policy.Gate(public).footprint
    brake, _ = committed.zero_proof(fixed.ProductionGate(public), policy, field, root,
                                   (lower[:stop + 1], upper[:stop + 1]))
    baseline = worker.read(DIAGNOSTIC / "drive/RESULT.json")["roots"]["RPP"]["standalone_brake"]
    assert brake == baseline and brake["admitted"]
    initial = fixed.rpccr_pose.initial(root)
    initial["state"][4] = root["lateral_m_s"]
    assert np.linalg.norm(initial["state"][3:5]) <= .003 and abs(initial["state"][5]) <= .003
    assert np.max(abs(np.asarray(initial["last_ctrl"])[2:])) <= 1e-10

    candidates = []
    for speed, curvature, distance in itertools.product(SPEEDS, CURVATURES, DISTANCES):
        motion = round(distance / (speed * shared.DT))
        assert abs(speed * curvature) <= speed / 1.32
        predictor = committed.control.predictor(fixed, worker.exact, public, initial)
        states = [predictor.state.copy()]
        controls = []
        for tick in range(motion + stop):
            request = (-speed, -speed * curvature) if tick < motion else (0., 0.)
            state, control = predictor.step(*request)
            states.append(state)
            controls.append(control)
        states, controls = np.asarray(states), np.asarray(controls)
        poses = states[:, :3]
        reverse_only = bool(controls[:, 2:].max() <= 1e-10)
        final_gear_rest = bool(np.max(abs(controls[-1, 2:])) <= 1e-10 and
                              np.linalg.norm(states[-1, 3:5]) <= .003 and abs(states[-1, 5]) <= .003)
        legal = (reverse_only and final_gear_rest and
                 committed.control.legal_state(states, controls, initial["last_ctrl"], public))
        static = float(policy.pose_values(field, poses).min() - shared.GEOMETRY_PADDING)
        proof, _ = committed.certificate(policy, field, poses, (lower[:len(poses)], upper[:len(poses)]),
                                         vehicle.count, legal, static)
        terminal = poses[-1].copy()
        terminal[:2] -= .30 * np.array([math.cos(terminal[2]), math.sin(terminal[2])])
        position_error = math.dist(terminal[:2], join[:2])
        yaw_error = abs(math.remainder(terminal[2] - join[2], math.tau))
        candidates.append({
            "reverse_speed_m_s": -speed, "curvature_per_m": curvature, "requested_distance_m": distance,
            "motion_native": motion, "stop_native": stop, "proof": proof,
            "controls_sha256": committed.digest(controls), "rear_targets_never_positive": reverse_only,
            "terminal_gear_rest": final_gear_rest, "terminal_rear_pose": terminal.tolist(),
            "join_position_error_m": position_error, "join_yaw_error_rad": yaw_error,
            "join_qualified": bool(proof["admitted"] and position_error <= .04 and yaw_error <= .04),
        })

    qualified = [row for row in candidates if row["join_qualified"]]
    selected = min(qualified, key=lambda row: row["join_position_error_m"] + row["join_yaw_error_rad"], default=None)
    # Actor truth is for offline coverage evaluation only, after candidate selection.
    truth = worker.exact.actor_at(setup["actor"], epoch + ages)
    gap = np.maximum(0., np.maximum(lower - truth, truth - upper)).max(axis=1)
    for row in candidates:
        row["actor_coverage_gap_m"] = float(gap[:row["motion_native"] + stop + 1].max())

    return {
        "completed": True, "root_native": vehicle.count, "measured_scans": len(vehicle.sensor_rows),
        "allocator_reconstruction_error": vehicle.maximum_ctrl_error, "target_forward_join_rear_pose": join.tolist(),
        "standalone_brake": brake, "candidate_count": len(candidates),
        "admitted_reverse_and_stop_count": sum(row["proof"]["admitted"] for row in candidates),
        "join_qualified_count": len(qualified), "selected": selected, "candidates": candidates,
        "maximum_actor_coverage_gap_m": float(gap.max()), "physical_authority": False,
        "new_physical_steps": 0, "new_formal_assignments": 0,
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
