"""Exercise the exact live gate on the previously verified measurement origins."""
import fcntl
import json
import math
import os

import numpy as np

from policy import Gate, KERNEL, ROOT, SCORER, model_inputs

OUT = ROOT / "runs/v2307_causal_crossing"
BRAKE = ROOT / "runs/v2305_crossing_brake"


def read(path):
    return json.loads(path.read_text())


def main():
    assert os.sched_getaffinity(0) == {2}
    verified = read(ROOT / "runs/v2306_crossing_resume/QUALIFY.json")
    checks = {}
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for row in verified["courses"]:
            name = row["case"]
            source = BRAKE / name / "BRAKE/drive"
            scans = SCORER.load_scans(source / "vehicle/SENSORS.json.gz")
            setup = read(source / "vehicle/SETUP.json")
            gate = Gate(setup)
            tick = row["samples"][0]["native_tick"]
            for scan in scans:
                if scan["native_tick"] > tick:
                    break
                gate.observe(scan)
            with np.load(source / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
                origin = model_inputs(trace, tick, setup, KERNEL.initial)
            stop, _ = gate.certify(origin, False)
            step, _ = gate.certify(origin, True)
            sample = row["samples"][0]["hypotheses"]
            assert abs(stop["minimum_raw_m"] - sample["HOLD"]["transverse"]["lower_m"]) <= 1e-10
            assert abs(step["minimum_raw_m"] - sample["RESUME"]["transverse"]["lower_m"]) <= 1e-10
            assert stop["admitted"] and step["admitted"] == name.endswith("_B")
            checks[name] = {"native_tick": tick, "held_minimum_m": stop["minimum_raw_m"],
                            "forward_minimum_m": step["minimum_raw_m"], "forward_admitted": step["admitted"]}
        path = SCORER.CROSSINGS / "visible_crossing_B/REFERENCE/drive"
        setup = read(path / "vehicle/SETUP.json")
        scan = SCORER.load_scans(path / "vehicle/SENSORS.json.gz")[0]
        known_gate = Gate(setup)
        known_gate.observe(scan)
        with np.load(path / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as origin, np.load(
            path / "vehicle/NATIVE_TRACE.npz", allow_pickle=False
        ) as trajectory:
            nq, nv = trajectory["qpos"].shape[1], trajectory["qvel"].shape[1]
            q, v = origin["state"][1:1+nq], origin["state"][1+nq:1+nq+nv]
        assert np.array_equal(q[:2], np.asarray(scan["xy"]))
        yaw = math.atan2(2 * (q[3]*q[6] + q[4]*q[5]), 1 - 2 * (q[5]**2 + q[6]**2))
        velocity = float(v[0]*math.cos(yaw) + v[1]*math.sin(yaw))
        initial = KERNEL.initial({"body": [*q[:2], yaw, velocity, v[5]],
                                  "steering": {"position": q[[7, 9]], "velocity": v[[6, 8]]},
                                  "controller_memory": {"last_ctrl": [0.] * 4, "integral": 0.}})
        initial["state"][4] = float(-v[0]*math.sin(yaw) + v[1]*math.cos(yaw))
        standby, _ = known_gate.certify(initial, False)
        assert standby["admitted"] and scan["native_tick"] == 0
        checks["initial_B"] = {"causal_hold_admitted": True, "native_tick": 0,
                               "hold_lower_m": standby["minimum_raw_m"]}
        with (OUT / "PREFLIGHT.json").open("x") as stream:
            json.dump({"passed": True, "physical_steps": 0, "checks": checks}, stream, indent=2)
            stream.write("\n")
        print(checks)


if __name__ == "__main__":
    main()
