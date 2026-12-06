"""Compare the already frozen tracking rule on two earlier RP-CCR histories."""
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import CAP, EXP, GEOMETRY, OUT, PARENT, RESPONSE_LENGTH, ROOT, ROOTS, SPEED, STOP, TRACKER_SOURCE, load


def tracker_module():
    dispatch = sys.modules["dispatch"]
    sys.modules["dispatch"] = load(TRACKER_SOURCE / "dispatch.py", "phase_v2626_frozen_tracker_dispatch")
    try:
        return load(TRACKER_SOURCE / "run.py", "phase_v2626_frozen_tracker")
    finally:
        sys.modules["dispatch"] = dispatch


def screen(phase, native, worker, modules, previous):
    driver, dense, fixed, _ = modules
    read, committed = worker.read, worker.committed
    geometry = read(GEOMETRY / "drive/RESULT.json")["phases"][phase]
    if geometry["forward_search"]["status"] != "PLANNED_FULL_POSE":
        return {"status": "unexecuted", "reason": "no qualified route", "root_native": native}
    task = geometry["forward_search"]["task"]
    folder = PARENT / f"{phase}-rp-ccr/drive/vehicle"
    setup = read(folder / "SETUP.json")
    public = worker.public_setup(setup)
    saved, trace, _, packets, commands, _ = worker.prefix.recorded_vehicle(folder, setup, dense)
    assert len(commands) == native
    for command in commands:
        if saved.count % 5 == 0:
            saved.scan()
        saved.step(command[1], command[2], command[5])
    packet = saved.scan()
    assert packet == packets[-1] and packet["time"] == trace["time"][-1]
    assert saved.maximum_ctrl_error == 0.
    np.testing.assert_allclose(saved.body()[:3], geometry["measured_body"], rtol=0, atol=1e-12)

    import policy

    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    _, history, fault = committed.control.geometry_screen.phase_history(actor, saved.sensor_rows)
    assert fault is None
    epoch = packet["time"]
    ages = np.arange(CAP + STOP + 1) * committed.shared.DT
    envelopes = committed.shared.hull(actor, history, epoch, ages, worker.periodic, policy.union_belief)
    bounds = envelopes["periodic_history"]
    if bounds is None:
        return {"status": "unexecuted", "reason": "fixed periodic envelope unavailable", "root_native": native}
    lower, upper = bounds
    root = fixed.live_origin(saved, epoch)
    field = policy.Gate(public).footprint
    brake, _ = committed.zero_proof(fixed.ProductionGate(public), policy, field, root,
                                    (lower[:STOP + 1], upper[:STOP + 1]))
    if not brake["admitted"]:
        return {"status": "refused", "standalone_brake": brake, "root_native": native}
    initial = fixed.rpccr_pose.initial(root)
    initial["state"][4] = root["lateral_m_s"]

    def measure(states, controls, requests, normal):
        assert len(states) == normal + STOP + 1 and np.all(requests[-STOP:] == 0.)
        legal = committed.control.legal_state(states, controls, initial["last_ctrl"], public)
        static = policy.pose_values(field, states[:, :3]) - committed.shared.GEOMETRY_PADDING
        proof, _ = committed.certificate(policy, field, states[:, :3], (lower[:len(states)], upper[:len(states)]),
                                         native, legal, float(static.min()))
        proof["controls_sha256"] = committed.digest(controls)
        terminal = states[-1]
        distance = math.dist(terminal[:2], task["goal_xy"])
        angle = abs(math.remainder(terminal[2] - task["goal_yaw"], math.tau))
        speed = float(np.linalg.norm(terminal[3:5]))
        return {"proof": proof, "motion_native": normal, "remaining_m": distance, "heading_error_rad": angle,
                "terminal_speed_m_s": speed, "worst_static_native_offset": int(static.argmin()),
                "requests_sha256": committed.digest(requests),
                "strict_terminal": bool(proof["admitted"] and distance <= .45 and angle <= .15 and speed <= .03)}

    states, controls, _, requests, normal = committed.control.route(
        fixed, worker.exact, public, initial, driver, task, range(CAP + STOP), "reference")
    reference = measure(states, controls, np.asarray(requests), normal)
    tracker = previous.AxleTracker(task["path"], SPEED, RESPONSE_LENGTH)
    states, controls, requests, normal = previous.track(tracker, committed, worker, fixed, public, initial, task)
    candidate = measure(states, controls, requests, normal)
    candidate["max_axle_cross_track_m"] = tracker.max_lateral

    truth = worker.exact.actor_at(setup["actor"], epoch + ages)
    gaps = np.maximum(0., np.maximum(lower - truth, truth - upper)).max(axis=1)
    for row in (reference, candidate):
        row["actor_coverage_gap_m"] = float(gaps[:row["motion_native"] + STOP + 1].max())
    qualified = candidate["strict_terminal"] and candidate["actor_coverage_gap_m"] <= 1e-7
    if qualified:
        (OUT / f"drive/{phase}-TRACKER_REQUESTS.json").write_text(
            json.dumps(requests.tolist(), separators=(",", ":")) + "\n")
    return {"status": "screened", "root_native": native, "standalone_brake": brake,
            "original_shared_follower": reference, "frozen_tracker": candidate, "qualified": qualified}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    common = load(EXP / "v2604_vertical_stopped_native_continuation/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        previous = tracker_module()
        worker = common.bind_worker()
        output = OUT / "drive/RESULT.json"
        output.parent.mkdir()
        modules = worker.committed.reference.modules()
        result = {phase: screen(phase, count, worker, modules, previous) for phase, count in ROOTS.items()}
        base.record.save(output, base.record.transport.encoded({
            "completed": True, "phases": result, "physical_authority": False,
            "new_physical_steps": 0, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
