"""Validate the prospective control entry against a complete archived trace."""
import fcntl
import gzip
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2352_online_entry_trace_validation"
BRANCH = ROOT / "runs/v2348_causal_parked_crossing_branch/visible_crossing_B/CAUSAL-LONG-REFUGE/drive"
SOURCE = ROOT / "experiments/v2351_online_causal_refuge/run.py"
PARENT = ROOT / "runs/phase-v2351-online-causal-refuge-20261206-transport/REMOTE_CLOSURE.json"
sys.path.insert(0, str(ROOT / "experiments/v2331_dynamic_axis_ablation"))
spec = importlib.util.spec_from_file_location("phase_v2352_prospective_entry", SOURCE)
online = importlib.util.module_from_spec(spec)
spec.loader.exec_module(online)
ref = online.branch.screen.ref


class SavedVehicle:
    def __init__(self, trace, state, packets, commands, setup):
        self.trace, self.packets, self.commands = trace, packets, commands
        self.actuator_ids = setup["actuator_ids"]
        self.adapter = ref.BASE.Metadata.make(ref.PRODUCTION.Adapter, setup)
        nq, nv = trace["qpos"].shape[1], trace["qvel"].shape[1]
        self.d = SimpleNamespace(qpos=state[1:1+nq], qvel=state[1+nq:1+nq+nv])
        self.count = 0
        self.rows, self.sensor_rows = [], []
        self.maximum_ctrl_error = 0.

    def scan(self):
        assert self.count % 5 == 0
        packet = self.packets[self.count//5]
        assert packet["native_tick"] == self.count
        if not self.sensor_rows or self.sensor_rows[-1]["native_tick"] != self.count:
            self.sensor_rows.append(packet)
        return packet

    def step(self, speed, yaw_rate, reverse):
        command = self.commands[self.count]
        assert [speed, yaw_rate, reverse] == [command[1], command[2], command[5]], self.count
        control = self.adapter.compute(*command[1:])
        error = float(np.max(abs(control-self.trace["ctrl"][self.count, self.actuator_ids])))
        assert error <= 1e-8, self.count
        self.maximum_ctrl_error = max(self.maximum_ctrl_error, error)
        self.d.qpos, self.d.qvel = self.trace["qpos"][self.count], self.trace["qvel"][self.count]
        self.rows.append({"qvel": self.d.qvel})
        self.count += 1

    def body(self):
        q, v = self.d.qpos, self.d.qvel
        yaw = math.atan2(2*(q[3]*q[6]+q[4]*q[5]), 1-2*(q[5]**2+q[6]**2))
        return [*q[:2], yaw, float(v[0]*math.cos(yaw)+v[1]*math.sin(yaw)), float(v[5])]


def main():
    assert os.sched_getaffinity(0) == {2}
    proof = ref.read(OUT / "SOURCE_READBACK.json")
    inherited = ref.read(PARENT)["git_readback"]["files"]
    assert str(SOURCE.relative_to(ROOT)) in inherited
    for name, expected in {**inherited, **proof["files"]}.items():
        assert online.branch.sha(ROOT / name) == expected, name
    setup = ref.read(BRANCH / "vehicle/SETUP.json")
    task = ref.read(online.ALT / "TASKS.json")["tasks"]["visible_crossing_B"]
    with gzip.open(BRANCH / "vehicle/SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    commands = ref.read(BRANCH / "vehicle/BODY_COMMANDS.json")
    evidence = OUT / "fixture"
    evidence.mkdir(exist_ok=False)
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant, np.load(BRANCH / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as data, np.load(
        BRANCH / "vehicle/INITIAL_STATE.npz", allow_pickle=False,
    ) as initial:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # Convert once: compressed NPZ keys would otherwise decompress for each tick.
        trace = {key: data[key] for key in ("ctrl", "qpos", "qvel")}
        gate = ref.GATES["RP-CCR-AXIS"](setup)
        vehicle = SavedVehicle(trace, initial["state"], packets, commands, gate.setup)
        normal, end = online.execute(vehicle, gate, evidence, task)
    trigger = ref.read(evidence / "LONG_CERTIFICATE.json")
    expected = ref.read(BRANCH / "BRANCH_CERTIFICATE.json")
    assert trigger["native_tick"] == expected["prefix_native"]
    assert all(trigger[key] == expected[key] for key in ("rollout_state_sha256", "rollout_ctrl_sha256"))
    assert normal == 5580 and end == "CERTIFIED_LONG_REFUGE"
    assert vehicle.count == len(commands) == 7780 and len(vehicle.sensor_rows) == len(packets)
    online.branch.write(OUT / "drive/RESULT.json", {"passed": True, "new_physical_steps": 0,
        "validated_command_rows": vehicle.count, "validated_measurement_rows": len(packets),
        "maximum_reconstructed_allocator_error": vehicle.maximum_ctrl_error,
        "measured_root_selected_native": trigger["native_tick"], "termination": end,
        "prior_physical_scope_not_reopened": True})


if __name__ == "__main__":
    main()
