"""Evaluate four policy rules on the same recorded B commitment roots."""
import gzip
import hashlib
import json
import os

import numpy as np

from dispatch import CASES, EXP, KEY, OUT, PARENT, ROOT, load


PULSES = (1600, 2100, 2600, 3100)
FIXED = 2100
STOP = 2200


def attempts(drive):
    return {row["native_tick"]: row for row in map(json.loads, (drive / "LONG_ATTEMPTS.jsonl").read_text().splitlines())}


def choices(actions):
    fixed = next(action for action in actions if action["pulse_native"] == FIXED)
    dense_fixed = fixed.get("dense", {})
    return {
        "broad_fixed": FIXED if fixed["broad"]["admitted"] else None,
        "broad_goal_aware": next((a["pulse_native"] for a in actions if a["broad_goal_admitted"]), None),
        "dense_fixed": FIXED if fixed["broad"]["legal_and_settled"] and "actor_lower_m" in dense_fixed
        and min(dense_fixed["actor_lower_m"], fixed["broad"]["static_m"]) >= fixed["broad"]["floor_m"] else None,
        "dense_goal_aware": next((a["pulse_native"] for a in actions if a.get("dense", {}).get("goal_admitted")), None),
    }


def verify_dense(actions, archive):
    by_pulse = {action["pulse_native"]: action for action in actions}
    for prior in archive["lengths_considered"]:
        check = by_pulse[prior["pulse_native"]]
        assert check["dense"]["goal_admitted"] == prior["admitted"]
        assert check["broad"]["admitted"] == prior["broad_admitted"]
        for key in ("rollout_ctrl_sha256", "rollout_state_sha256", "stop_native", "static_m", "floor_m"):
            assert check["broad"][key] == prior[key], key
        assert check["dense"]["actor_lower_m"] == prior["actor_m"]
        assert check["broad"]["actor_m"] == prior["broad_actor_m"]
        assert check["terminal_distance_m"] == prior["predicted_goal_distance_m"]
        assert check["terminal_heading_error_rad"] == prior["predicted_goal_heading_rad"]


def study(run, analysis, exact, case):
    scope = PARENT / case
    initial = scope / KEY / "LONG/drive"
    alternative = scope / KEY / "DENSE/drive"
    vehicle = initial / "vehicle"
    read = run.ref.read
    prefix = read(scope / "PAIR/drive/RESULT.json")["shared_prefix"]["same_measured_prefix_native"]
    dense_log = attempts(alternative)
    broad_log = attempts(initial)
    assert set(dense_log) == {tick for tick in broad_log if tick <= prefix}
    assert dense_log[prefix]["admitted"]
    task = read(scope / "CANDIDATE_TASKS.json")["tasks"][KEY]
    setup = read(vehicle / "SETUP.json")
    run.entry.OUT = scope
    gate = run.Gate(setup)
    actuator = exact.exact_adapter(run.ref, setup)
    commands = read(vehicle / "BODY_COMMANDS.json")
    actor = setup["actor"]
    with gzip.open(vehicle / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    rows, cursor = [], 0
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
        qpos, qvel, ctrl = trace["qpos"], trace["qvel"], trace["ctrl"][:, setup["actuator_ids"]]
        assert np.max(np.abs(exact.actor_at(actor, trace["time"]) - trace["mocap_pos"][:, 0, :2])) <= 1e-7
        for scan in scans:
            tick = scan["native_tick"]
            if tick > max(broad_log):
                break
            gate.observe(scan)
            if tick not in broad_log:
                continue
            while cursor < tick:
                assert np.array_equal(actuator.compute(*commands[cursor][1:]), ctrl[cursor]), cursor
                cursor += 1
            assert tick + max(PULSES) <= task["normal_native_cap"]
            origin = run.ref.origin_module.physical_origin(qpos[tick-1], qvel[tick-1], actuator)
            actions = [analysis.certificate(run, exact, gate, origin, scan["time"], pulse, task, actor)
                       for pulse in PULSES]
            fixed = next(action for action in actions if action["pulse_native"] == FIXED)
            assert all(broad_log[tick][key] == value for key, value in fixed["broad"].items())
            if tick in dense_log:
                verify_dense(actions, dense_log[tick])
            for action in actions:
                assert action["broad_coverage_excess_m"] <= 1e-7
                assert action.get("dense", {}).get("coverage_excess_m", 0.) <= 1e-7
                action["evaluator_ticks_beyond_archived_trace"] = max(0, tick + action["pulse_native"] + STOP - len(qpos))
            rows.append({"native_tick": tick, "within_common_prefix": tick <= prefix,
                         "admitted_pulses": choices(actions), "actions": actions})
    assert [row["native_tick"] for row in rows] == sorted(broad_log)
    first = {
        rule: next(([row["native_tick"], pulse] for row in rows
                    if (pulse := row["admitted_pulses"][rule]) is not None), None)
        for rule in rows[0]["admitted_pulses"]
    }
    assert first["dense_goal_aware"] == [prefix, dense_log[prefix]["pulse_native"]]
    return {"case": case, "exact_shared_prefix_native": prefix, "rows": rows, "first_admitted": first}


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    proof = json.loads((OUT / "SOURCE_READBACK.json").read_text())
    assert all(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha for path, sha in proof["files"].items())
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    run = load(EXP / "v2390_dense_causal_prospective/run.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    analysis = load(EXP / "v2414_a_observation_first_dense/screen.py")
    with base.locks():
        rows = [study(run, analysis, exact, case) for case in CASES]
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"cases": rows, "new_physical_steps": 0, "new_formal_tasks": 0}, stream, allow_nan=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
