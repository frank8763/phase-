"""Compare projected decision poses on exact saved causal roots."""
import gzip
import json
import math
import os
import sys

import numpy as np

from dispatch import ARMS, CASE, EXP, OUT, PARENT, ROOT, load


def evaluate(policy, fixture, evaluator, arm):
    directory = PARENT / arm
    drive = directory / CASE / "NAVIGATE/drive"
    files = drive / "vehicle"
    setup = policy.ref.read(files / "SETUP.json")
    commands = policy.ref.read(files / "BODY_COMMANDS.json")
    with gzip.open(files / "SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    with np.load(files / "NATIVE_TRACE.npz", allow_pickle=False) as data, np.load(
        files / "INITIAL_STATE.npz", allow_pickle=False
    ) as initial:
        trace = {name: data[name] for name in ("qpos","qvel","ctrl")}
        vehicle = fixture.SavedVehicle(trace, initial["state"], packets, commands, setup)
        truth = evaluator.actor_at(setup["actor"], data["time"])
        assert float(np.max(abs(truth-data["mocap_pos"][:,0,:2]))) <= 1e-7
    vehicle.adapter = evaluator.exact_adapter(policy.ref, setup)
    policy.dense.entry.OUT = directory
    gate = policy.dense.Gate(setup)
    for tick in range(2751):
        if tick % 5 == 0:
            gate.observe(vehicle.scan())
        if tick < 2750:
            command = commands[tick]
            vehicle.step(command[1], command[2], command[5])
    assert vehicle.count == 2750 and vehicle.maximum_ctrl_error == 0.
    time = packets[2750//5]["time"]
    root = policy.base.current_origin(vehicle)
    previous, = [row["certificate"] for line in (drive / "ACTIVE_OBSERVATION.jsonl").read_text().splitlines()
                 if (row := json.loads(line))["action"] == "LATE" and row["native"] == 2750]
    results = {}
    for steps in ((750, 1000) if arm == "stationary" else (750,)):
        policy.dense.online.branch.PULSE = steps
        proof, states, lower, upper = policy.dense.base_certificate(gate, root, time)
        assert len(states) == steps+2200+1 and proof["stop_native"] == 2200
        future = evaluator.actor_at(setup["actor"], time+.01*np.arange(len(states)))
        excess = np.min(np.max(np.maximum(lower-future[:,None,:],future[:,None,:]-upper),axis=2),axis=1)
        assert float(excess.max()) <= 1e-7
        if steps == 750:
            assert proof == previous
        results[str(steps)] = {
            "prediction": proof, "decision_pose_4000": states[1250, :3].tolist(),
            "observed_actor_coverage_excess_m": max(0., float(excess.max())),
        }
    return results


def main():
    assert sys.argv[1:] == ["delayed","compute"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    locks = load(EXP / "v2323_global_static_pair/dispatch.py").locks
    policy = load(EXP / "v2439_a_causal_paired_navigation/run.py")
    fixture = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    evaluator = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    with locks():
        frozen = policy.ref.read(OUT / "SOURCE_READBACK.json")
        assert all(policy.dense.online.branch.sha(ROOT / name) == digest for name, digest in frozen["files"].items())
        rows = {arm: evaluate(policy, fixture, evaluator, arm) for arm in ARMS}
    delayed = rows["stationary"]["1000"]
    x, y = delayed["decision_pose_4000"], rows["active"]["750"]["decision_pose_4000"]
    distance = math.dist(x[:2], y[:2])
    heading = abs(math.remainder(x[2]-y[2], math.tau))
    (OUT / "drive").mkdir()
    policy.dense.online.branch.write(OUT / "drive/RESULT.json", {
        "passed": True, "native_source_root": 2750, "native_comparison_pose": 4000,
        "rows": rows, "decision_distance_error_m": distance, "decision_heading_error_rad": heading,
        "within_matching_tolerance": distance <= .04 and heading <= .035,
        "delayed_command_passes_original_gate": delayed["prediction"]["admitted"],
        "new_physical_steps": 0, "new_formal_tasks": 0,
    })


if __name__ == "__main__":
    main()
