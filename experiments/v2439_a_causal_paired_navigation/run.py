"""Run the fixed A two-arm schedule with a live full-ray commitment."""
import gzip
import json
import math
import os
import sys

import numpy as np

from dispatch import ARMS, CASE, EXP, HERE, OUT as WAVE, PARENT, ROOT, RUNS, load


REFERENCE = RUNS / "v2356_crossing_a_visible_reference"
SCREEN = RUNS / "v2438_a_later_causal_ray_history/drive/RESULT.json"
STOP, EARLY, LATE, TRIGGER, INTERVAL = 2200, 250, 750, 2750, 250
DECISION, FINISH = 4000, 3400
OUT = None


dense = load(EXP / "v2390_dense_causal_prospective/run.py")
ref, base = dense.ref, dense.base
ray = load(EXP / "v2424_exact_ray_observation_support/rays.py")
range_contract = load(EXP / "v2437_a_causal_full_ray_history/screen.py").range_outer


def scoped(arm):
    global OUT
    assert arm in ARMS
    OUT = WAVE / arm
    dense.entry.OUT = OUT


def refined_forecast(gate, task, history, stamp, current, speed_settled):
    proof, poses, broad_lo, broad_hi = current
    cells = np.asarray(gate.estimate["outer_state_cells"])
    x = [float(cells[:, 0, 0].min()), float(cells[:, 1, 0].max())]
    observed = []
    for scan, prior in history:
        interval, _ = range_contract(ray, scan, gate.setup["known"], x, prior)
        observed.append((scan["time"], *interval))
    future = stamp+.01*np.arange(len(poses))
    interval = dense.refined.bounds(observed, future)
    proof = {**proof, "broad_actor_m": proof["actor_m"], "broad_admitted": proof["admitted"],
             "live_full_ray_frames": len(observed), "measured_settled": speed_settled, "admitted": False}
    distance = math.dist(poses[-1, :2], task["goal_xy"])
    heading = abs(math.remainder(float(poses[-1, 2])-task["goal_yaw"], math.tau))
    proof.update(predicted_goal_distance_m=distance, predicted_goal_heading_rad=heading)
    if interval is None:
        return proof, poses, broad_lo, broad_hi
    lo, hi = broad_lo.min(axis=1), broad_hi.max(axis=1)
    lo[:, 1], hi[:, 1] = np.maximum(lo[:, 1], interval[0]), np.minimum(hi[:, 1], interval[1])
    if np.any(lo > hi):
        return proof, poses, broad_lo, broad_hi
    lo, hi = lo[:, None], hi[:, None]
    geo = dense.online.branch.screen
    actor_m = float(geo.GEOMETRY.dynamic_lower(geo.motion_tracker, gate.footprint, poses[:, :3], lo, hi).min()-.002)
    proof.update(actor_m=actor_m, lower_tube_sha256=geo.digest(lo), upper_tube_sha256=geo.digest(hi),
                 dense_available=True, admitted=bool(speed_settled and proof["legal_and_settled"]
                    and distance <= .45 and heading <= .15
                    and min(actor_m, proof["static_m"]) >= proof["floor_m"]))
    return proof, poses, lo, hi


def execute(vehicle, gate, output, task, audit=None):
    assert task["task_id"] == CASE and task["stop_native"] == STOP and DECISION+FINISH <= task["normal_native_cap"]
    first = EARLY if OUT.name == "active" else 0
    expected = ref.read(OUT / "REGISTERED_CERTIFICATES.json")
    history = []
    with (output / "ACTIVE_OBSERVATION.jsonl").open("x", buffering=1) as journal:
        fault = None

        def log(kind, tick, proof, used):
            row = {"action": kind, "native": tick, "certificate": proof, "used": used, "tracking_fault": fault}
            journal.write(json.dumps(row, allow_nan=False)+"\n")

        def scan():
            nonlocal fault
            rows = vehicle.sensor_rows
            packet = rows[-1] if rows and rows[-1]["native_tick"] == vehicle.count else vehicle.scan()
            if fault is None:
                try:
                    gate.observe(packet)
                    if vehicle.count <= DECISION and vehicle.count == len(history)*5:
                        prior = [-5., 5.]
                        if gate.estimate is not None:
                            cells = np.asarray(gate.estimate["outer_state_cells"])
                            prior = [float(cells[:, 0, 1].min()), float(cells[:, 1, 1].max())]
                        history.append(({key: packet[key] for key in ("xy", "yaw", "time", "ranges")}, prior))
                except (AssertionError, ValueError, RuntimeError) as error:
                    fault = f"{type(error).__name__}: {error}"
            return packet

        def certify(pulse, continuing=False):
            packet = scan()
            if fault is not None:
                return None
            online = dense.online
            online.branch.PULSE = pulse
            result = dense.base_certificate(gate, base.current_origin(vehicle), packet["time"])
            assert len(result[1]) == pulse+STOP+1 and result[0]["stop_native"] == STOP
            if continuing:
                assert len(history) == DECISION//5+1
                window = online.rules.SETTLED_WINDOW
                settled = bool(online.rules.settled([row["qvel"] for row in vehicle.rows[-window:]]))
                result = refined_forecast(gate, task, history, packet["time"], result, settled)
            return vehicle.count, *result

        def issue(end, command, reserve):
            stamp, proof, poses, lo, hi = reserve
            begin = vehicle.count
            assert stamp <= begin < end <= stamp+len(poses)-1
            if audit is not None:
                audit(begin, end, stamp, proof, poses, lo, hi)
            while vehicle.count < end:
                if vehicle.count % 5 == 0:
                    scan()
                vehicle.step(command, 0., False)

        speed = dense.online.rules.SPEED
        reserved = certify(first)
        assert reserved is not None and reserved[1]["admitted"] and reserved[1] == expected["initial"]
        log("INITIAL", 0, reserved[1], True)
        reserve_origin = first
        issue(INTERVAL, speed if first else 0., reserved)
        for tick in range(INTERVAL, TRIGGER+1, INTERVAL):
            assert vehicle.count == tick
            current = certify(0)
            accepted = current is not None and current[1]["admitted"]
            log("HOLD", tick, current[1] if current else None, accepted)
            if not accepted:
                issue(reserve_origin+STOP, 0., reserved)
                return reserve_origin, "OBSERVATION_RENEWAL_REFUSED"
            reserved, reserve_origin = current, tick
            if tick < TRIGGER:
                issue(tick+INTERVAL, 0., reserved)
        current = certify(LATE)
        accepted = current is not None and current[1]["admitted"] and current[1] == expected["late"]
        log("LATE", TRIGGER, current[1] if current else None, accepted)
        if not accepted:
            issue(TRIGGER+STOP, 0., reserved)
            return TRIGGER, "LATE_SENSING_REQUEST_NOT_ADMITTED"
        prefix = TRIGGER+LATE
        issue(prefix, speed, current)
        issue(DECISION, 0., current)
        try:
            final = certify(FINISH, continuing=True)
        except Exception as error:
            fault = f"{type(error).__name__}: {error}"
            final = None
        accepted = final is not None and final[1]["admitted"]
        log("FINISH", DECISION, final[1] if final else None, accepted)
        if not accepted:
            issue(prefix+STOP, 0., current)
            return prefix, "FINAL_CAUSAL_REQUEST_REFUSED"
        issue(DECISION+FINISH, speed, final)
        issue(DECISION+FINISH+STOP, 0., final)
        return DECISION+FINISH, "CERTIFIED_A_NAVIGATION"


def verify_sources():
    for path, digest in ref.read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert dense.online.branch.sha(ROOT / path) == digest, path


def rehearse():
    fixture = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    locks = load(EXP / "v2323_global_static_pair/dispatch.py").locks
    source = PARENT / OUT.name / CASE / "PEEK/drive/vehicle"
    task = ref.read(OUT / "CANDIDATE_TASKS.json")["tasks"]["visible_crossing_B"]
    setup = ref.read(source / "SETUP.json")
    commands = ref.read(source / "BODY_COMMANDS.json")
    with gzip.open(source / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    expected = next(row for row in ref.read(SCREEN)["cases"]
                    if row["arm"] == OUT.name and row["native_tick"] == DECISION)
    contract = expected["history_forecasts"]["all_frames"]

    class FirstNewCommand(Exception):
        pass

    class Vehicle(fixture.SavedVehicle):
        def step(self, speed, yaw_rate, reverse):
            i = self.count
            if [speed, yaw_rate, reverse] != [commands[i][1], commands[i][2], commands[i][5]]:
                raise FirstNewCommand(i)
            super().step(speed, yaw_rate, reverse)
            assert np.array_equal(self.adapter.last, self.trace["ctrl"][i, self.actuator_ids])

    evidence = OUT / "REHEARSAL"
    evidence.mkdir()
    with locks(), np.load(source / "NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        source / "INITIAL_STATE.npz", allow_pickle=False
    ) as initial:
        rows = {name: trace[name] for name in ("qpos", "qvel", "ctrl")}
        vehicle = Vehicle(rows, initial["state"], scans, commands, setup)
        vehicle.adapter = exact.exact_adapter(ref, setup)
        try:
            finish, reason = execute(vehicle, dense.Gate(setup), evidence, task)
        except FirstNewCommand as error:
            assert contract["clears_original_gate"] and error.args[0] == DECISION
        else:
            assert not contract["clears_original_gate"] and vehicle.count == finish+STOP
            assert reason == "FINAL_CAUSAL_REQUEST_REFUSED"
    log = [json.loads(line) for line in (evidence / "ACTIVE_OBSERVATION.jsonl").read_text().splitlines()]
    last = log[-1]
    assert last["action"] == "FINISH" and last["native"] == DECISION
    proof = last["certificate"]
    assert proof["actor_m"] == contract["actor_clearance_m"]
    assert last["used"] == contract["clears_original_gate"]
    dense.online.branch.write(OUT / "REHEARSAL_RESULT.json", {
        "passed": True, "same_prior_commands": vehicle.count, "planned_finishing_certificate": proof,
        "new_physical_steps": 0,
    })


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    arm, operation = sys.argv[1:]
    scoped(arm)
    verify_sources()
    if operation == "preflight":
        rehearse()
        return
    assert operation == "capture"
    admission = ref.read(OUT / "ADMISSION_READBACK.json")
    assert admission["rehearsal_sha256"] == dense.online.branch.sha(OUT / "REHEARSAL_RESULT.json")
    base.HERE, base.OUT = HERE, OUT
    base.SCOPE = OUT / CASE / "NAVIGATE/drive"
    base.TASKS = OUT / "CANDIDATE_TASKS.json"
    base.SCORER.CROSSINGS = REFERENCE
    base.Gate, base.execute = dense.Gate, execute
    base.main()


if __name__ == "__main__":
    main()
