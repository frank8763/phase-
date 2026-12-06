"""Qualify the earlier measured brake switch, then use the proven runner."""
import hashlib
import os
import sys

import numpy as np

from dispatch import ARMS, BLOCK, EXP, HERE, OUT, ROOT, bind_worker, load, physical


def preflight(runner, scoped, arm):
    phase, method = scoped.ARMS[arm]
    refuge = runner.prefix.refuge_for(phase)
    modules = refuge.reference.modules()
    _, dense, fixed, _ = modules
    import policy

    directory = physical.OUT / arm / "drive"
    folder = directory / "vehicle"
    setup = runner.read(folder / "SETUP.json")
    public = runner.public_setup(setup)
    calibrated = runner.prefix
    vehicle, trace, _, _, commands, contacts = calibrated.recorded_vehicle(folder, setup, dense)
    comparator, start, _ = scoped.EPISODES[phase]
    query = runner.read(directory / "DECISION.json")["query"]
    assert all(row[1:3] == query["command"] and not row[5] for row in commands[start:start + BLOCK])

    def advance_saved(end):
        for command in commands[vehicle.count:end]:
            if vehicle.count % 5 == 0:
                vehicle.scan()
            vehicle.step(command[1], command[2], command[5])
        return vehicle.scan()

    advance_saved(start)
    calibrated.match_recorded(vehicle, trace, contacts, comparator / "vehicle", start, True)
    verdict, authority = runner.decision(vehicle, setup, modules, refuge, phase, method, query)
    assert verdict["advance_native"] == BLOCK
    origin, predicted, tube, minimum = authority
    assert origin == start and len(predicted) == BLOCK + scoped.STOP + 1
    lower, upper = (tube[key][:, 0] for key in ("lo", "hi"))
    shared = runner.committed.shared
    actual = shared.poses(trace["qpos"][start - 1:start + BLOCK])
    assert np.allclose(actual[0], predicted[0], rtol=0., atol=1e-10)
    field = policy.Gate(public).footprint
    static = policy.pose_values(field, predicted) - shared.GEOMETRY_PADDING
    actor = policy.motion_tracker.paired_rectangle_clearance(
        field, predicted, (lower + upper) / 2, (upper - lower) / 2) - shared.PADDING
    bound = np.minimum(static, actor)
    assert abs(float(bound.min()) - minimum) <= 1e-10
    motion = slice(1, BLOCK + 1)
    translation = np.linalg.norm(actual[1:, :2] - predicted[motion, :2], axis=1)
    delta = actual[1:, 2] - predicted[motion, 2]
    yaw = abs(np.arctan2(np.sin(delta), np.cos(delta)))
    reserve = bound[motion] - .15 - translation - np.hypot(.44, .375) * yaw

    switch = advance_saved(start + BLOCK)
    root = fixed.live_origin(vehicle, switch["time"])
    production = fixed.ProductionGate(public)
    stop, _ = runner.committed.zero_proof(
        production, policy, field, root, (lower[BLOCK:], upper[BLOCK:]))
    assert stop["native"] == start + BLOCK and stop["predicted_steps"] == scoped.STOP
    assert switch["time"] == trace["time"][start + BLOCK - 1]
    return {"admitted": bool(reserve.min() >= 0. and stop["admitted"]), "departure_native": start,
            "switch_native": start + BLOCK, "motion_certificate": verdict["motion_and_brake"],
            "measured_switch_brake": stop, "minimum_measured_prefix_reserve_m": float(reserve.min()),
            "worst_prefix_native": start + int(np.argmin(reserve)) + 1,
            "switch_translation_error_m": float(translation[-1]), "switch_heading_error_rad": float(yaw[-1]),
            "actuator_reconstruction_error": vehicle.maximum_ctrl_error}


def main():
    scoped = bind_worker(HERE)
    runner = load(physical.HERE / "run.py", "phase_2602_frozen_runner")
    if sys.argv[2:] == ["capture"]:
        runner.main()
        return
    assert sys.argv[1:] == ["saved", "preflight"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        results = {arm: preflight(runner, scoped, arm) for arm in ARMS}
        report = OUT / "PRECHECK/drive/RESULT.json"
        report.parent.mkdir(parents=True)
        base.record.save(report, base.record.transport.encoded({
            "admitted": all(row["admitted"] for row in results.values()), "arms": results,
            "new_physical_steps": 0, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
