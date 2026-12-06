"""Reconstruct RPP's saved terminal approach and score its original duration bank."""
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import DRIVE, EXP, OUT, ROOT, load


def rows(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def load_pair():
    scope = EXP / "v2748_north_offset_dynamic_paired_transfer"
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(scope / "dispatch.py", "phase_v2768_pair_config")
        return load(scope / "run.py", "phase_v2768_north_pair")
    finally:
        sys.modules["dispatch"] = previous


def evaluate(base):
    pair = load_pair()
    _, capture, worker, environment = pair.modules()
    import policy

    durations = (2100, 1600, 800, 400, 160, 80, 5)
    assert tuple(capture.DURATIONS) == durations and pair.STOP == 2200
    _, dense, fixed, _ = environment
    recorded = base.read(DRIVE / "RESULT.json")
    setup = base.read(DRIVE / "vehicle/SETUP.json")
    goal = pair.public_task(pair.ZERO / recorded["phase"] / "TASK.json")
    vehicle, _, _, _, commands, _ = worker.prefix.recorded_vehicle(DRIVE / "vehicle", setup, dense)
    comm = worker.committed
    public = {name: setup[name] for name in pair.reference.PUBLIC_KEYS}
    actor = comm.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    field, production = policy.Gate(public).footprint, fixed.ProductionGate(public)
    ages = np.arange(durations[0] + pair.STOP + 1) * comm.shared.DT
    journal = rows(DRIVE / "DECISIONS.jsonl")
    holds = {row["native"]: row for row in journal if row["kind"] == "hold"}
    motions = {row["native"]: row for row in journal if row["kind"] == "motion"}
    replies = {row["native"]: row for row in rows(DRIVE / "NATIVE_REPLIES.jsonl")}
    assert set(holds) == set(replies) == {8300, 10400, 12500, 14600}
    assert set(motions) == {8300, 10400, 12500} and recorded["movement_native"] == 6300
    assert recorded["classification"] == "other_nonarrival" and recorded["termination"] == "no_forward_progress_reply"
    history, screened, reverse = [], [], None
    for tick in range(14601):
        if tick % 5 == 0:
            packet = vehicle.scan()
            actor.observe({key: packet[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")})
            estimate = actor.axis_gate.estimate
            if estimate is not None and tick % 50 == 0:
                cells = np.asarray(estimate["outer_state_cells"])
                history.append((packet["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))
        if tick in holds:
            reply = replies[tick]
            assert packet["native_tick"] == vehicle.count == tick and capture.identity(packet) == reply["observation_sha256"]
            command = reply["response"]["command"]
            stamp = packet["time"]
            root = fixed.live_origin(vehicle, stamp)
            mode = holds[tick]["forecast"]
            envelope = comm.shared.hull(actor, history, stamp, ages, worker.periodic, policy.union_belief)[mode]
            truth = worker.exact.actor_at(setup["actor"], stamp + ages)
            gap = float(max(0., np.maximum(envelope[0] - truth, truth - envelope[1]).max()))
            hold, _ = comm.zero_proof(production, policy, field, root, tuple(v[:pair.STOP + 1] for v in envelope))
            assert gap <= 1e-7 and hold == holds[tick]["proof"] and hold["admitted"]
            if tick == 14600:
                assert reply["response"]["wrapper_or_native_return"] == "RPP_COMMAND_OUTSIDE_DECLARED_FORWARD_DOMAIN"
                assert command[0] == -.05 and reply["response"]["status"] == 0
                reverse = {"native": tick, "command": command, "standalone_brake": hold, "actor_coverage_gap_m": gap}
                break
            motion = motions[tick]
            assert reply["route_index"] == motion["route_index"] and command == motion["command"]
            start_distance = math.dist(vehicle.body()[:2], goal["goal_xy"])
            candidates = []
            for duration in durations:
                inputs = np.vstack((np.broadcast_to(command, (duration, 2)), np.zeros((pair.STOP, 2))))
                n = len(inputs) + 1
                proof, _, predicted = comm.sequence_proof(
                    fixed, worker.exact, public, policy, field, root, tuple(v[:n] for v in envelope), inputs)
                distance = math.dist(predicted[-1, :2], goal["goal_xy"])
                heading = abs(math.remainder(float(predicted[-1, 2]) - goal["goal_yaw"], math.tau))
                progress = start_distance - distance
                at_goal = capture.pose_reached(predicted[-1], goal)
                if duration == motion["motion_native"]:
                    assert proof == motion["proof"] and progress == motion["goal_progress_m"] and at_goal == motion["predicted_goal"]
                candidates.append({"duration": duration, "proof": proof, "goal_progress_m": progress,
                                   "distance_m": distance, "heading_error_rad": heading, "predicted_pose_goal": at_goal,
                                   "eligible": proof["admitted"] and progress >= .005})
            screened.append({"native": tick, "command": command, "registered_duration": motion["motion_native"],
                             "actor_coverage_gap_m": gap, "candidates": candidates})
        if tick < 14600:
            row = commands[tick]
            vehicle.step(row[1], row[2], row[5])
    assert vehicle.count == 14600 and vehicle.maximum_ctrl_error == 0. and len(screened) == 3
    assert reverse is not None
    return {"screened": screened, "reverse_reply": reverse, "new_native_queries": 0, "new_vehicle_steps": 0,
            "new_physical_replay_steps": 0, "original_classification": recorded["classification"]}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, expected in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
        drive = OUT / "drive"
        drive.mkdir()
        try:
            result = evaluate(base)
        except Exception as error:
            base.record.save(drive / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_native_queries": 0, "new_vehicle_steps": 0,
            }))
            raise
        base.record.save(drive / "RESULT.json", base.record.transport.encoded(result))


if __name__ == "__main__":
    main()
