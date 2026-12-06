"""Check a faster request at every original admitted RP-CCR decision."""
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import EXP, LAYOUTS, OUT, ROOT, load


def json_lines(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def screen(base, pair, capture, worker, environment, policy, scope, sign):
    drive = scope / f"{sign}-rp-ccr" / "drive"
    end = base.read(drive / "RESULT.json")
    phase = end["phase"]
    setup = base.read(drive / "vehicle/SETUP.json")
    goal = pair.public_task(pair.ZERO / phase / "TASK.json")
    holds, motions = {}, {}
    for row in json_lines(drive / "DECISIONS.jsonl"):
        if row["kind"] == "hold":
            assert row["native"] not in holds
            holds[row["native"]] = row
        if row["kind"] == "motion":
            assert row["native"] not in motions
            motions[row["native"]] = row
    replies = {(row["native"], row["attempt"]): row for row in json_lines(drive / "NATIVE_REPLIES.jsonl")}
    assert end["movement_native"] == sum(row["motion_native"] for row in motions.values())
    _, dense, fixed, _ = environment
    committed = worker.committed
    saved = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    trace, state, packets, commands, _ = pair.tape(drive)
    vehicle = saved.SavedVehicle(trace, state, packets, commands, setup)
    vehicle.adapter = worker.exact.exact_adapter(dense.ref, setup)
    public = {key: setup[key] for key in pair.reference.PUBLIC_KEYS}
    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    field = policy.Gate(public).footprint
    production = fixed.ProductionGate(public)
    decoder = pair.scoped(EXP / "v2671_vertical_equal_long_four_methods", "block_policy.py", "phase_v2756_frozen_profile_decoder")
    decoder.DURATIONS = capture.DURATIONS
    ages = np.arange(capture.DURATIONS[0] + pair.STOP + 1) * committed.shared.DT
    history, examined = [], []
    for tick in range(len(commands) + 1):
        if tick % 5 == 0:
            packet = vehicle.scan()
            actor.observe({key: packet[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")})
            estimate = actor.axis_gate.estimate
            if estimate is not None and tick % 50 == 0:
                cells = np.asarray(estimate["outer_state_cells"])
                history.append((packet["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))
        if tick in motions:
            motion = motions[tick]
            duration = motion["motion_native"]
            reply = replies[(tick, motion["attempt"])]
            assert reply["route_index"] == motion["route_index"]
            assert reply["observation_sha256"] == capture.identity(packet)
            profile = decoder.profile_prefix(reply["response"]["profile"])
            assert len(profile) >= duration
            sequence = profile[:duration]
            assert np.all(sequence[:, 0] == .08)
            faster = np.column_stack((np.full(duration, .10), sequence[:, 1] / .08 * .10))
            assert np.all(np.abs(faster[:, 1]) <= .10 / 1.32 + 1e-12)
            stamp = packet["time"]
            assert vehicle.count == packet["native_tick"] == tick
            root = fixed.live_origin(vehicle, stamp)
            origin = math.dist(vehicle.body()[:2], goal["goal_xy"])
            mode = holds[tick]["forecast"]
            envelope = committed.shared.hull(actor, history, stamp, ages, worker.periodic, policy.union_belief)[mode]
            truth = worker.exact.actor_at(setup["actor"], stamp + ages)
            gap = float(max(0., np.maximum(envelope[0] - truth, truth - envelope[1]).max()))
            assert gap <= 1e-7
            hold, _ = committed.zero_proof(production, policy, field, root, tuple(v[:pair.STOP + 1] for v in envelope))
            assert hold == holds[tick]["proof"] and hold["admitted"]
            results = {}
            for speed, prefix in ((.08, sequence), (.10, faster)):
                requests = np.vstack((prefix, np.zeros((pair.STOP, 2))))
                n = len(requests) + 1
                proof, _, predicted = committed.sequence_proof(
                    fixed, worker.exact, public, policy, field, root, (envelope[0][:n], envelope[1][:n]), requests)
                progress = origin - math.dist(predicted[-1, :2], goal["goal_xy"])
                at_goal = capture.pose_reached(predicted[-1], goal)
                if speed == .08:
                    assert committed.digest(requests) == motion["requests_sha256"]
                    assert proof == motion["proof"] and progress == motion["goal_progress_m"]
                    assert at_goal == motion["predicted_goal"] and proof["admitted"]
                results[str(speed)] = {"proof": proof, "predicted_progress_m": progress, "predicted_goal": at_goal}
            original, fast = results["0.08"], results["0.1"]
            gain = fast["predicted_progress_m"] - original["predicted_progress_m"]
            goal_preserved = not original["predicted_goal"] or fast["predicted_goal"]
            examined.append({"native": tick, "duration_native": duration, "forecast_mode": mode,
                             "actor_coverage_gap_m": gap, "speed": results, "predicted_progress_gain_m": gain,
                             "original_goal_preserved": goal_preserved, "eligible": fast["proof"]["admitted"]
                             and fast["predicted_progress_m"] >= .005 and gain >= .005 and goal_preserved})
        if tick < len(commands):
            command = commands[tick]
            vehicle.step(command[1], command[2], command[5])
    assert vehicle.count == len(commands) and vehicle.maximum_ctrl_error == 0.
    assert len(examined) == len(motions)
    return {"status": "screened", "original_classification": end["classification"], "segments": examined}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for relative, digest in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() == digest, relative
        inputs = base.read(OUT / "INPUTS.json")
        layouts = {}
        for key, (scope, _) in LAYOUTS.items():
            source = EXP / scope.name
            previous = sys.modules["dispatch"]
            try:
                sys.modules["dispatch"] = load(source / "dispatch.py", f"phase_v2756_{key}_inputs")
                pair = load(source / "run.py", f"phase_v2756_{key}_pair")
            finally:
                sys.modules["dispatch"] = previous
            _, capture, worker, environment = pair.modules()
            import policy

            layouts[key] = {sign: screen(base, pair, capture, worker, environment, policy, scope, sign)
                            if inputs[key][sign] else {"status": "source_unavailable", "segments": []}
                            for sign in ("positive", "negative")}
        drive = OUT / "drive"
        drive.mkdir()
        base.record.save(drive / "RESULT.json", base.record.transport.encoded({
            "layouts": layouts, "new_physical_steps": 0, "new_proposal_calls": 0, "new_formal_assignments": 0,
        }))


if __name__ == "__main__":
    main()
