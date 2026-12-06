"""Recompute the three recorded admission disagreements at a second request speed."""
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import EXP, OUT, ROOT, WITNESSES, load


def lines(path):
    return [json.loads(row) for row in path.read_text().splitlines()]


def evaluate(base, pair, witness, scope, sign, tick, duration):
    _, capture, worker, environment = pair.modules()
    import policy

    left, right = (scope / f"{sign}-{method}" / "drive" for method in ("rp-ccr", "rp-ccr-axis"))
    setup = base.read(left / "vehicle/SETUP.json")
    assert setup == base.read(right / "vehicle/SETUP.json")
    terminal = base.read(left / "RESULT.json")
    task = pair.public_task(pair.ZERO / terminal["phase"] / "TASK.json")
    trace, state, packets, commands, contacts = pair.tape(left)
    peer, other_state, other_packets, other_commands, other_contacts = pair.tape(right)
    assert np.array_equal(state, other_state) and set(trace) == set(peer)
    assert all(np.array_equal(trace[name][:tick], peer[name][:tick]) for name in trace)
    assert packets[:tick // 5 + 1] == other_packets[:tick // 5 + 1]
    assert [row[1:] for row in commands[:tick]] == [row[1:] for row in other_commands[:tick]]
    assert contacts[:tick + 1] == other_contacts[:tick + 1]
    records = []
    for drive in (left, right):
        hold, = [row for row in lines(drive / "DECISIONS.jsonl") if row.get("native") == tick and row["kind"] == "hold"]
        candidate, = [row for row in lines(drive / "DECISIONS.jsonl") if row.get("native") == tick and
                      row["kind"] == "candidate" and row["attempt"] == 0 and row["motion_native"] == duration]
        reply, = [row for row in lines(drive / "NATIVE_REPLIES.jsonl") if row["native"] == tick and row["attempt"] == 0]
        records.append((hold, candidate, reply))
    first, second = [record[2] for record in records]
    assert first["observation_sha256"] == second["observation_sha256"] and first["route_index"] == second["route_index"]
    profiles = [{name: value for name, value in row["response"]["profile"].items() if name != "elapsed_s"}
                for row in (first, second)]
    assert profiles[0] == profiles[1]
    assert records[0][1]["proof"]["admitted"] and not records[1][1]["proof"]["admitted"]
    decoder = pair.scoped(EXP / "v2671_vertical_equal_long_four_methods", "block_policy.py", "phase_v2753_frozen_profile_decoder")
    decoder.DURATIONS = capture.DURATIONS
    profile = decoder.profile_prefix(first["response"]["profile"])
    assert len(profile) >= duration
    native = profile[:duration]
    assert np.all(native[:, 0] == .08)
    faster = np.column_stack((np.full(duration, .10), native[:, 1] / .08 * .10))
    assert np.all(np.abs(faster[:, 1]) <= .10 / 1.32 + 1e-12)

    _, dense, fixed, _ = environment
    delegated = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    vehicle = delegated.SavedVehicle(trace, state, packets, commands, setup)
    vehicle.adapter = worker.exact.exact_adapter(dense.ref, setup)
    public = {key: setup[key] for key in pair.reference.PUBLIC_KEYS} if hasattr(pair, "reference") else {
        key: setup[key] for key in pair.PUBLIC_KEYS}
    committed = worker.committed
    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    history = []
    for current in range(tick + 1):
        if current % 5 == 0:
            packet = vehicle.scan()
            actor.observe({key: packet[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")})
            estimate = actor.axis_gate.estimate
            if estimate is not None and current % 50 == 0:
                cells = np.asarray(estimate["outer_state_cells"])
                history.append((packet["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))
        if current < tick:
            command = commands[current]
            vehicle.step(command[1], command[2], command[5])
    assert vehicle.maximum_ctrl_error == 0. and capture.identity(packet) == first["observation_sha256"]
    stamp = packet["time"]
    root = fixed.live_origin(vehicle, stamp)
    origin = math.dist(vehicle.body()[:2], task["goal_xy"])
    ages = np.arange(capture.DURATIONS[0] + pair.STOP + 1) * committed.shared.DT
    hulls = committed.shared.hull(actor, history, stamp, ages, worker.periodic, policy.union_belief)
    truth = worker.exact.actor_at(setup["actor"], stamp + ages)
    field = policy.Gate(public).footprint
    gate = fixed.ProductionGate(public)
    output = {}
    for variant, (hold, expected, _) in zip(("full", "axis_only"), records, strict=True):
        mode = hold["forecast"]
        bounds = hulls[mode]
        gap = float(max(0., np.maximum(bounds[0] - truth, truth - bounds[1]).max()))
        assert gap <= 1e-7
        root_brake, _ = committed.zero_proof(gate, policy, field, root, tuple(x[:pair.STOP + 1] for x in bounds))
        assert root_brake == hold["proof"] and root_brake["admitted"]
        modes = {}
        for speed, candidate in ((.08, native), (.10, faster)):
            requests = np.vstack((candidate, np.zeros((pair.STOP, 2))))
            n = len(requests) + 1
            proof, _, predicted = committed.sequence_proof(fixed, worker.exact, public, policy, field, root,
                                                            (bounds[0][:n], bounds[1][:n]), requests)
            progress = origin - math.dist(predicted[-1, :2], task["goal_xy"])
            if speed == .08:
                assert committed.digest(requests) == expected["requests_sha256"]
                assert proof == expected["proof"] and progress == expected["goal_progress_m"]
            modes[str(speed)] = {"proof": proof, "predicted_progress_m": progress,
                                 "passes_progress_and_complete_brake": proof["admitted"] and progress >= .005}
        output[variant] = {"forecast_mode": mode, "actor_coverage_gap_m": gap, "speed": modes}
    return {"witness": witness, "native": tick, "duration_native": duration, "variants": output}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, digest in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        results = {}
        for name, (scope, _, sign, tick, duration) in WITNESSES.items():
            source = EXP / scope.name
            previous = sys.modules["dispatch"]
            try:
                sys.modules["dispatch"] = load(source / "dispatch.py", f"phase_v2753_{name}_inputs")
                pair = load(source / "run.py", f"phase_v2753_{name}_pair")
            finally:
                sys.modules["dispatch"] = previous
            results[name] = evaluate(base, pair, name, scope, sign, tick, duration)
        drive = OUT / "drive"
        drive.mkdir()
        base.record.save(drive / "RESULT.json", base.record.transport.encoded({
            "witnesses": results, "new_physical_steps": 0, "new_proposal_calls": 0, "new_formal_assignments": 0,
        }))


if __name__ == "__main__":
    main()
