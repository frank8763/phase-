"""Run the archived reference with a periodic intersection after its refusal."""
import gzip
import json
import sys

import numpy as np

from dispatch import EXP, HERE, OUT, SOURCE, TICK, V2817, load


parent = load(EXP / "v2813_staggered_common_delay_references/run.py", "phase_periodic_reference_parent")
pair = load(EXP / "v2817_staggered_same_input_brake/run.py", "phase_periodic_candidate_pair")
periodic = load(EXP / "v2361_crossing_periodic_constraint_tube/tube.py", "phase_periodic_history_contractor")
WAIT, STOP, bind, modules = parent.WAIT, parent.STOP, parent.bind, parent.modules
original_execute = parent.execute


def read(path):
    return json.loads(path.read_bytes())


def check_prefix(vehicle, source, output):
    assert vehicle.count == TICK
    names = ("time", "qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat")
    with np.load(source / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
        for name in names:
            if hasattr(vehicle, "trace"):
                actual = vehicle.trace[name][:TICK]
            else:
                actual = np.asarray([row[name] for row in vehicle.rows[:TICK]])
            assert np.array_equal(actual, trace[name][:TICK]), name
    with gzip.open(source / "SENSORS.json.gz", "rt") as stream:
        assert vehicle.sensor_rows == json.load(stream)[: TICK // 5 + 1]
    with gzip.open(source / "CONTACTS.json.gz", "rt") as stream:
        contacts = json.load(stream)[: TICK + 1]
    if hasattr(vehicle, "contacts"):
        actual_contacts = json.loads(json.dumps(vehicle.contacts[: TICK + 1]))
    else:
        with gzip.open(output.parent / "vehicle/CONTACTS.json.gz", "rt") as stream:
            actual_contacts = json.load(stream)[: TICK + 1]
    assert actual_contacts == contacts
    assert [row[1:] for row in vehicle.commands[:TICK]] == [row[1:] for row in read(source / "BODY_COMMANDS.json")[:TICK]]
    baseline = (source.parent / "REFERENCE_CERTIFICATES.jsonl").read_bytes().splitlines(keepends=True)
    assert json.loads(baseline[-2])["tick"] == TICK
    assert output.read_bytes() == b"".join(baseline[:-2])


class ConditionalForecast:
    def __init__(self, axis, vehicle, source, output, dt, horizon):
        self.axis = axis
        self.footprint = axis.footprint
        self.vehicle, self.source, self.output = vehicle, source, output
        self.ages = np.arange(horizon + 1) * dt
        self.history = []

    def observe(self, packet):
        self.axis.observe(packet)
        estimate = self.axis.axis_gate.estimate
        if estimate is not None and packet["native_tick"] % 50 == 0:
            cells = np.asarray(estimate["outer_state_cells"])
            self.history.append((packet["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))

    def bundle(self):
        axis = self.axis.bundle()
        tick = self.vehicle.count
        if tick < TICK:
            return axis
        if tick == TICK:
            check_prefix(self.vehicle, self.source, self.output)
            assert axis is not None
        if axis is None:
            return None
        changed = pair.paired_forecast(axis, self.history, self.ages, periodic)
        return axis if changed is None else changed


def execute(vehicle, setup, task, driver, dense, fixed, geometry, output, entry, callback=None, matched_prefix=None):
    source = SOURCE / output.parents[1].name / "drive/vehicle"
    expected = read(V2817)["roots"]["positive"]["periodic_intersection"]
    assert expected["admitted"] and expected["motion_native"] == 5 and expected["stop_native"] == 2200
    method = "RP-CCR-AXIS"
    factory = dense.ref.GATES[method]
    steer = parent.reference.steer
    original_evaluate = steer.evaluate
    def bound_gate(public):
        return ConditionalForecast(factory(public), vehicle, source, output, setup["dt"], steer.FORECAST)

    def evaluate(*args, **kwargs):
        proof = original_evaluate(*args, **kwargs)
        if vehicle.count == TICK:
            assert proof[0] == expected, "first periodic proof differs from V2817"
        return proof

    dense.ref.GATES[method], steer.evaluate = bound_gate, evaluate
    try:
        normal, reason, fault = original_execute(vehicle, setup, task, driver, dense, fixed, geometry,
                                                 output, entry, callback, matched_prefix)
        if normal < TICK and fault is None:
            fault = "The captured prefix did not reach the registered continuation root"
        return normal, reason, fault
    finally:
        dense.ref.GATES[method], steer.evaluate = factory, original_evaluate


if __name__ == "__main__":
    assert OUT.name == HERE.name
    parent.execute = execute
    parent.main()
