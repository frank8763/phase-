"""Rehearse shared sampling and applied SCCR memory in the paired backend."""

from contextlib import nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget, STOP_TICKS
from experiments.v2907_sccr_direct_pair.paired_backend import PairedBackend


class SoftwareVehicle:
    def __init__(self):
        self.count = 0
        self.d = SimpleNamespace(time=0., qvel=np.zeros(2))
        self.sensor_rows = []
        self.commands = []
        self.actor = None

    def body(self):
        return (0., 0., 0., 0., 0.)

    def scan(self):
        if not self.sensor_rows or self.sensor_rows[-1]["native_tick"] != self.count:
            self.sensor_rows.append({"native_tick": self.count, "time": self.d.time,
                                     "xy": [0., 0.], "yaw": 0., "ranges": [3.] * 32})
        return self.sensor_rows[-1]

    def step(self, speed, yaw, recovery):
        self.commands.append([self.d.time, speed, yaw, 0., 0., recovery])
        self.count += 1
        self.d.time = self.count * .01


class SoftwareMemory:
    def __init__(self):
        self.last = 0
        self.receipts = []

    def advance_stationary(self, segment, start, end, journal, *, authorized_advance):
        assert authorized_advance and start["native_tick"] == self.last
        assert len(journal) == end["native_tick"] and all(row[1:3] == [0., 0.] for row in journal[self.last:])
        self.last = end["native_tick"]
        self.receipts.append(segment)
        return {"native_tick": self.last}

    def previous_action(self):
        return {"origin_native": self.last}

    def propose(self, record):
        assert record["native_tick"] == self.last
        return {"token": str(self.last), "request": [.08, 0., False]}

    def commit_motion(self, end, token, journal):
        assert int(token) == self.last and len(journal) == end["native_tick"] == self.last + 5
        assert all(row[1:3] == [.08, 0.] for row in journal[-5:])
        self.last = end["native_tick"]
        self.receipts.append("motion")
        return {"native_tick": self.last}

    def reject(self, root, token, journal):
        assert root["native_tick"] == int(token) == len(journal) == self.last
        self.receipts.append("refused")


def main():
    assert os.sched_getaffinity(0) == {0}
    vehicle, memory = SoftwareVehicle(), SoftwareMemory()
    events, sampled = [], []
    budget = DecisionBudget(clock=lambda: 0.)

    def capture(root, scan, limit):
        limit.remaining()
        assert root["native_tick"] == scan["native_tick"] == vehicle.count
        frame = {"native": vehicle.count, "scan": scan, "blocks": {}}
        return frame, {}, {}

    def policy_capture(root, scan, blocks, wp, previous, *, pair_sensor_qualified, budget):
        assert budget is limit and pair_sensor_qualified and wp == 1
        assert root["native_tick"] == scan["native_tick"] == previous["origin_native"]
        return {"native_tick": root["native_tick"]}

    def origin(plant, stamp):
        return {"native_tick": plant.count, "sim_time": stamp, "body": list(plant.body())}

    class SoftwareBackend(PairedBackend):
        def _exchange(self, operation, root, budget, **fields):
            assert operation == "sccr_certificate" and root["native_tick"] == vehicle.count and budget is limit
            assert fields["command"] == [.08, 0., False]
            return {"reason": "forward", "solver_calls": 1, "certificate_durations": [5],
                    "commands": [[.08, 0.]] * 5, "proof": {"native": vehicle.count, "predicted_steps": 2205}}

    limit = budget
    source = SimpleNamespace(body_path=[[0., 0.], [1., 0.]], goal_xy=[1., 0.], capture=policy_capture)
    backend = SoftwareBackend(vehicle, {}, SimpleNamespace(live_origin=origin), {}, "SCCR-CP",
                              Path.cwd(), {}, events.append, sensors=SimpleNamespace(capture=capture),
                              save_frame=lambda frame, raw, profile: sampled.append(frame["native"]),
                              policy=source, memory=memory, actor_peer=SimpleNamespace(decision=nullcontext))
    stopped = np.zeros((STOP_TICKS, 2))
    backend.measure(budget)
    backend.advance(stopped, segment="initial_prefix")
    assert sampled == list(range(0, STOP_TICKS, 5))
    root = backend.measure(budget)
    refused = backend.propose(root, {}, 0, budget)
    assert refused["token"] == "2200"
    backend.reject_pending()
    backend.advance(stopped[:500], segment="wait")
    assert sampled[-1] == 2695
    root = backend.measure(budget)
    proposal = backend.propose(root, {}, 0, budget)
    result = backend.certify(root, {}, proposal, 100, budget)
    clock_hooks = []
    backend.advance(result.commands, segment="motion",
                    on_send=lambda: clock_hooks.append(("send", vehicle.count)),
                    on_applied=lambda count, journal: clock_hooks.append(("applied", count, journal[-1][1])))
    assert clock_hooks == [("send", 2700), ("applied", 2701, .08)]
    backend.advance(stopped, segment="complete_stop")
    backend.measure(budget)
    assert memory.receipts == ["initial_prefix", "refused", "wait", "motion", "complete_stop"]
    assert sampled == list(range(0, vehicle.count + 1, 5)) and vehicle.count == 4905

    root = Path(__file__).resolve().parents[2]
    paths = [Path(__file__).resolve(), Path(__file__).resolve().with_name("paired_backend.py")]
    print(json.dumps({
        "status": "PAIRED_BACKEND_SENSOR_AND_APPLIED_MEMORY_VERIFIED_OFFLINE",
        "scope": "software vehicle, policy, clearance proofs and capture",
        "shared_sampling_clock_contiguous": True,
        "sensor_after_prefix_sampled_in_decision": True,
        "recorded_control_memory_transitions": memory.receipts,
        "dispatch_and_applied_step_verified": True,
        "physical_model_solver_and_vehicle_calls": 0,
        "source_sha256": {str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest() for path in paths},
    }, indent=2))


if __name__ == "__main__":
    main()
