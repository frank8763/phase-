"""Test matched time and pulse selections on actual active-view evidence."""
import fcntl
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / "v2422_a_measured_view_comparison"
ACTIVE = RUNS / "v2421_a_active_view_capture"
OLD = RUNS / "v2414_a_observation_first_dense"
CASE = "visible_crossing_A"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name,path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def compare():
    previous = load(EXP / "v2414_a_observation_first_dense/screen.py")
    causal = load(EXP / "v2390_dense_causal_prospective/run.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    read = causal.ref.read
    drive = ACTIVE / CASE / "PEEK/drive"
    vehicle = drive / "vehicle"
    setup = read(vehicle / "SETUP.json")
    task = read(ACTIVE / "CANDIDATE_TASKS.json")["tasks"]["visible_crossing_B"]
    outcome = read(drive / "RESULT.json")
    assert outcome["full_stop_complete"] and outcome["stop_native"] == 2200
    assert read(drive / "TRAJECTORY_AUDIT.json")["passed"]
    stationary = read(OLD / "drive/RESULT.json")["cases"][0]
    baseline = {row["native_tick"]: row for row in stationary["roots"]}
    journal = [json.loads(row) for row in (drive / "ACTIVE_OBSERVATION.jsonl").read_text().splitlines()]
    roots = {row["native"]: row for row in journal if row["action"] == "RENEW" and row["admitted"]}
    assert set(roots) <= set(range(250, 3001, 250))
    causal.entry.OUT = ACTIVE
    gate = causal.Gate(setup)
    actuator = exact.exact_adapter(causal.ref,setup)
    commands = read(vehicle / "BODY_COMMANDS.json")
    with gzip.open(vehicle / "SENSORS.json.gz","rt") as stream:
        packets = json.load(stream)
    restored, rows = 0, []
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as data:
        q, v = data["qpos"], data["qvel"]
        ctrl = data["ctrl"][:,setup["actuator_ids"]]
        for packet in packets:
            tick = packet["native_tick"]
            if tick > max(roots,default=0):
                break
            gate.observe(packet)
            if tick not in roots:
                continue
            while restored < tick:
                assert np.array_equal(actuator.compute(*commands[restored][1:]),ctrl[restored]),restored
                restored += 1
            origin = causal.ref.origin_module.physical_origin(q[tick-1],v[tick-1],actuator)
            hold = previous.certificate(causal,exact,gate,origin,packet["time"],0,task,setup["actor"])
            assert hold["broad"] == roots[tick]["certificate"]
            assert hold["broad_coverage_excess_m"] <= 1e-7
            current = [previous.certificate(causal,exact,gate,origin,packet["time"],p,task,setup["actor"])
                       for p in previous.PULSES]
            before = baseline[tick]["forward_actions"]
            assert [item["pulse_native"] for item in before] == list(previous.PULSES)
            rows.append({"native":tick,"before":before,"active":current,
                         "actual_pose":q[tick-1,:2].tolist(),
                         "active_actor_track_visible":gate.estimate is not None})
    assert [row["native"] for row in rows] == sorted(roots)
    verified = []
    for row in rows:
        for action in row["active"]:
            dense = action.get("dense",{})
            if dense.get("goal_admitted") and dense["coverage_excess_m"] <= 1e-7:
                verified.append({"native":row["native"],"pulse_native":action["pulse_native"],
                                 "certificate":action["broad"],"dense_forecast":dense})
    return {"matched_roots": rows,"causally_admitted_covered_actions":verified,
            "actual_active_observation_native":outcome["actual_native"],
            "reconstructed_control_prefix":restored,"new_physical_steps":0,"new_formal_tasks":0}


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    source = json.loads((OUT/"SOURCE_READBACK.json").read_text())["files"]
    assert all(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==sha for name,sha in source.items())
    with (RUNS/"v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        RUNS/"v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner,plant):
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        report=compare()
    with (OUT/"drive/RESULT.json").open("x") as stream:
        json.dump(report,stream,indent=2,allow_nan=False)
        stream.write("\n")


if __name__=="__main__":
    main()
