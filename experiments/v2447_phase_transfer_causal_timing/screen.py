"""Read the causal timing grid on the measured +2-second pair."""
import gzip
import hashlib
import json
import math
import os

import numpy as np

from dispatch import CASE, EXP, OUT, PARENT, ROOT, load


PULSES = (3000, 3400, 3800)
STOP = 2200


def study(run, helper, exact, audit, scope, arm, ticks):
    drive = scope / CASE / "NAVIGATE/drive"
    vehicle = drive / "vehicle"
    run.dense.entry.OUT = scope
    setup = helper.read(vehicle / "SETUP.json")
    task = helper.read(PARENT / "TASKS.json")["tasks"][CASE]
    live = next(json.loads(line) for line in (drive / "ACTIVE_OBSERVATION.jsonl").read_text().splitlines()
                if json.loads(line)["action"] == "FINISH")
    actor = setup["actor"]
    commands = helper.read(vehicle / "BODY_COMMANDS.json")
    with gzip.open(vehicle / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    gate = run.dense.Gate(setup)
    act = exact.exact_adapter(run.ref, setup)
    history, rows, cursor = [], {}, 0
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
        assert np.max(abs(exact.actor_at(actor, trace["time"])-trace["mocap_pos"][:, 0, :2])) <= 1e-7
        ctrl = trace["ctrl"][:, setup["actuator_ids"]]
        for scan in scans:
            native = scan["native_tick"]
            if native > max(ticks):
                break
            gate.observe(scan)
            prior = [-5., 5.]
            if gate.estimate is not None:
                cells = np.asarray(gate.estimate["outer_state_cells"])
                prior = [float(cells[:, 0, 1].min()), float(cells[:, 1, 1].max())]
            history.append(({key: scan[key] for key in ("xy", "yaw", "time", "ranges")}, prior))
            if native not in ticks:
                continue
            assert len(history) == native//5+1
            window = run.dense.online.rules.SETTLED_WINDOW
            actual_vel = trace["qvel"][native-window:native]
            if not run.dense.online.rules.settled(actual_vel) or gate.estimate is None:
                rows[native] = {"native_tick": native, "status": "unsettled_or_untracked", "actions": []}
                continue
            while cursor < native:
                assert np.array_equal(act.compute(*commands[cursor][1:]), ctrl[cursor]), cursor
                cursor += 1
            origin = run.ref.origin_module.physical_origin(trace["qpos"][native-1], trace["qvel"][native-1], act)
            result = []
            for pulse in PULSES:
                assert native+pulse <= task["normal_native_cap"]
                run.dense.online.branch.PULSE = pulse
                broad = run.dense.base_certificate(gate, origin, scan["time"])
                proof, state, lo, hi = run.refined_forecast(gate, task, history, scan["time"], broad, True)
                assert len(state) == pulse+STOP+1
                if native == 4000 and pulse == 3400:
                    assert live["native"] == native and proof == live["certificate"] and proof["admitted"] == live["used"]
                truth = exact.actor_at(actor, scan["time"]+.01*np.arange(len(state)))
                error = audit.actor_coverage(lo, hi, truth)
                assert error <= 1e-7
                assert all(math.isfinite(proof[key]) for key in ("actor_m", "static_m", "floor_m"))
                result.append({**proof, "offline_actor_coverage_excess_m": error,
                               "offline_actor_clearance_m": audit.actual_clearance(state, truth, actor["radius_m"])})
            rows[native] = {"native_tick": native, "status": "computed", "actions": result}
    return {"arm": arm, "rows": [rows.get(tick, {"native_tick": tick, "status": "unexecuted", "actions": []})
                                  for tick in ticks]}


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    hashes = json.loads((OUT / "SOURCE_READBACK.json").read_text())["files"]
    assert all(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha for path, sha in hashes.items())
    helper = load(EXP / "v2323_global_static_pair/dispatch.py")
    policy = load(EXP / "v2439_a_causal_paired_navigation/run.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    audit = load(EXP / "v2414_a_observation_first_dense/screen.py")
    with helper.locks():
        grid = (3750, 4000, 4250, 4500)
        report = [study(policy, helper, exact, audit, PARENT / arm, arm, grid)
                  for arm in ("stationary", "active")]
    payload = json.dumps({"cases": report, "actual_live_checkpoint": 4000,
                          "new_physical_steps": 0, "new_formal_tasks": 0}, allow_nan=False, indent=2)+"\n"
    with (OUT / "drive/RESULT.json").open("x") as stream:
        stream.write(payload)


if __name__ == "__main__":
    main()
