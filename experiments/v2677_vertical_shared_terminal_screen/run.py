"""Screen the same complete terminal arc bank on every eligible stopped tape."""
import hashlib
import math
import os
import sys

import numpy as np

from dispatch import EXP, OUT, PARENT, ROOT, load


STOP = 2200
DURATIONS = (160, 320, 480, 640)
SPEEDS = (.04, -.04, .06)


def bind_reference():
    home = EXP / "v2637_staggered_signed_reference_physical"
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(home / "dispatch.py")
        return load(home / "run.py", "phase_v2677_signed_proof")
    finally:
        sys.modules["dispatch"] = previous


def evaluate(base, runner, modules, label, row):
    import policy

    worker = runner.worker
    committed = runner.committed
    _, dense, fixed, _ = modules
    folder = PARENT / label / "drive/vehicle"
    setup = base.read(folder / "SETUP.json")
    public = worker.public_setup(setup)
    trace, _, _, packets, commands, _ = worker.prefix.recorded_vehicle(folder, setup, dense)
    assert len(commands) == row["physical_steps"]
    assert all(command[1:3] == [0., 0.] and not command[5] for command in commands[-STOP:])
    for command in commands:
        if trace.count % 5 == 0:
            trace.scan()
        trace.step(command[1], command[2], command[5])
    packet = trace.scan()
    assert packet == packets[-1] and trace.maximum_ctrl_error <= 1e-8
    assert np.linalg.norm(trace.d.qvel[:2]) <= .003 and abs(trace.d.qvel[5]) <= .003
    assert np.max(abs(trace.adapter.last[2:])) <= 1e-10
    goal = setup["case"]["goal_xy"]
    task_source = ROOT / "runs/v2625_vertical_rpccr_tracking_transfer_geometry/drive/RESULT.json"
    yaw = base.read(task_source)["phases"][row["phase"]]["forward_search"]["task"]["goal_yaw"]
    distance, heading = runner.pose(trace, goal, yaw)
    assert abs(distance - row["terminal_distance_m"]) <= 1e-12
    assert abs(heading - row["terminal_heading_error_rad"]) <= 1e-12

    root = fixed.live_origin(trace, packet["time"])
    initial = fixed.rpccr_pose.initial(root)
    initial["state"][4] = root["lateral_m_s"]
    field = policy.Gate(public).footprint
    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    _, history, fault = committed.control.geometry_screen.phase_history(actor, trace.sensor_rows)
    assert fault is None
    ages = np.arange(DURATIONS[-1] + STOP + 1) * committed.shared.DT
    bounds = committed.shared.hull(actor, history, packet["time"], ages, worker.periodic,
                                  policy.union_belief)["periodic_history"]
    lower, upper = bounds
    hold, _ = committed.zero_proof(fixed.ProductionGate(public), policy, field, root,
                                   (lower[:STOP + 1], upper[:STOP + 1]))
    attempts = []
    if hold["admitted"]:
        stop = np.zeros((STOP, 2))
        for speed in SPEEDS:
            gear = int(math.copysign(1, speed))
            turn = math.copysign(abs(speed) / 1.32, -math.remainder(trace.body()[2] - yaw, math.tau))
            for duration in DURATIONS:
                predictor = committed.control.predictor(fixed, worker.exact, public, initial)
                commands = np.vstack((np.broadcast_to((speed, turn), (duration, 2)), stop))
                static, poses = runner.certify(predictor, commands, gear, field, policy, public)
                samples = len(poses)
                legal = static["legal"] and static["gear_sign_valid"] and static["stopped"]
                dynamic, _ = committed.certificate(policy, field, poses, (lower[:samples], upper[:samples]),
                                                     trace.count, legal, static["static_lower_m"])
                terminal_distance = math.dist(poses[-1, :2], goal)
                terminal_heading = abs(math.remainder(poses[-1, 2] - yaw, math.tau))
                attempts.append({"command": [speed, turn], "motion_native": duration, "static": static,
                                 "certificate": dynamic, "terminal_distance_m": terminal_distance,
                                 "terminal_heading_rad": terminal_heading,
                                 "modeled_strict_endpoint": bool(dynamic["admitted"] and terminal_distance <= .45
                                                                 and terminal_heading <= .15),
                                 "qualified": bool(dynamic["admitted"] and terminal_distance <= .34
                                                   and terminal_heading <= .10)})
    truth = worker.exact.actor_at(setup["actor"], packet["time"] + ages)
    gap = float(np.maximum(0., np.maximum(lower - truth, truth - upper)).max())
    assert gap <= 1e-7
    return {"source_classification": row["classification"], "root_native": trace.count,
            "initial_distance_m": distance, "initial_heading_rad": heading, "standalone_brake": hold,
            "attempts": attempts, "selected": min((row for row in attempts if row["qualified"]),
                                                key=lambda row: (row["motion_native"], row["terminal_heading_rad"]), default=None),
            "actor_coverage_gap_m": gap}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        registered = base.read(OUT / "ELIGIBILITY.json")
        runner = bind_reference()
        sys.modules["dispatch"] = runner.common.physical
        modules = runner.committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        results = {label: evaluate(base, runner, modules, label, row)
                   for label, row in registered.items() if row["screen_eligible"]}
        drive = OUT / "drive"
        drive.mkdir()
        base.record.save(drive / "RESULT.json", base.record.transport.encoded({
            "completed": True, "registered": registered, "results": results, "new_physical_steps": 0,
            "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
