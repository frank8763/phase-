"""Evaluate every in-domain native proposal under the same causal supervisor."""
from collections import Counter
import gzip
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import DURATIONS, EPISODES, EXP, OUT, ROOT, ROUTE, STOP, load, screen


def read(path):
    return json.loads(path.read_bytes())


def restore(phase, replay, exact, dense):
    drive, departure, controls = EPISODES[phase]
    folder = drive / "vehicle"
    setup = read(folder / "SETUP.json")
    commands = read(folder / "BODY_COMMANDS.json")
    with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as data, np.load(
        folder / "INITIAL_STATE.npz", allow_pickle=False,
    ) as initial:
        trace = {name: data[name] for name in ("qpos", "qvel", "ctrl", "time", "mocap_pos")}
        state = initial["state"]
    assert len(commands) == len(trace["time"])
    public = {name: setup[name] for name in ("known", "actuator_ids", "limits", "slew_per_second", "dt")}
    vehicle = replay.SavedVehicle(trace, state, packets, commands, public)
    vehicle.adapter = exact.exact_adapter(dense.ref, public)
    for command in commands[:departure]:
        if vehicle.count % 5 == 0:
            vehicle.scan()
        vehicle.step(command[1], command[2], command[5])
    packet = vehicle.scan()
    assert packet["time"] == trace["time"][departure - 1] and packet["native_tick"] == departure
    assert vehicle.count == departure and vehicle.maximum_ctrl_error == 0.
    return vehicle, packet, setup, public, trace, controls


def evaluate(phase, committed, exact, replay, native, periodic, modules, manifest, output):
    driver, dense, fixed, _ = modules
    vehicle, packet, setup, public, trace, controls = restore(phase, replay, exact, dense)
    import policy

    task = read(ROUTE / f"horizontal_{phase}_limit/TASK.json")
    solver_task = {key: task[key] for key in ("path", "goal_xy")}
    departure = vehicle.count
    with np.load(controls / f"{departure}_modeled_reference_MODELED_PLAN.npz", allow_pickle=False) as plan:
        requests, recorded_lo, recorded_hi = (plan[name] for name in ("requests", "actor_lower", "actor_upper"))
    maximum = DURATIONS[-1]
    assert len(requests) > maximum + STOP and len(recorded_lo) == len(requests) + 1
    prod, field = fixed.ProductionGate(public), policy.Gate(public).footprint
    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    first, history, fault = committed.control.geometry_screen.phase_history(actor, vehicle.sensor_rows)
    assert first is not None and fault is None
    ages = np.arange(len(requests) + 1) * committed.shared.DT
    envelope = committed.shared.hull(actor, history, packet["time"], ages, periodic, policy.union_belief)
    lo, hi = envelope["periodic_history"]
    assert np.array_equal(lo, recorded_lo) and np.array_equal(hi, recorded_hi)
    root = fixed.live_origin(vehicle, packet["time"])
    hold, _ = committed.zero_proof(prod, policy, field, root, (lo[:STOP + 1], hi[:STOP + 1]))
    brake = np.zeros((STOP, 2))
    archived_proof, _, _ = committed.sequence_proof(
        fixed, exact, public, policy, field, root, (lo[:maximum + STOP + 1], hi[:maximum + STOP + 1]),
        np.vstack((requests[:maximum], brake)))
    earlier = read(screen.OUT / "drive/RESULT.json")["phases"][phase]["blocks"][0]
    assert (earlier["relative_begin"], earlier["relative_end"]) == (0, maximum)
    reference = earlier["envelopes"]["periodic_history"]
    assert hold == reference["standalone_brake"] and archived_proof == reference["motion_and_brake"]
    assert hold["admitted"] and archived_proof["admitted"]
    distance_at_root = math.dist(vehicle.body()[:2], task["goal_xy"])
    proposals = {}
    with (output / f"{phase}.jsonl").open("x", buffering=1) as log:
        for method in native.METHODS:
            folder = OUT / "solvers" / phase / method
            inputs = folder / "inputs"
            inputs.mkdir(parents=True)
            (inputs / "SETUP.json").write_text(json.dumps(public, sort_keys=True) + "\n")
            view = native.ControllerView(vehicle, packet, inputs)
            proposal = native.native_query(driver, manifest, method, solver_task, view, folder)
            if "command" in proposal and not all(math.isfinite(x) for x in proposal["command"]):
                proposal["command"] = [x if math.isfinite(x) else str(x) for x in proposal["command"]]
            log.write(json.dumps({"method": method, "kind": "query", **proposal}, allow_nan=False) + "\n")
            horizons = {}
            if proposal["status"] == "in_domain":
                for length in DURATIONS:
                    scheduled = np.vstack((np.broadcast_to(proposal["command"], (length, 2)), brake))
                    limit = length + STOP + 1
                    proof, _, states = committed.sequence_proof(
                        fixed, exact, public, policy, field, root, (lo[:limit], hi[:limit]), scheduled)
                    distance = math.dist(states[-1, :2], task["goal_xy"])
                    heading = abs(math.remainder(states[-1, 2] - task["goal_yaw"], math.tau))
                    speed = float(np.linalg.norm(states[-1, 3:5]))
                    reduction = distance_at_root - distance
                    result = {"motion_native": length, "stop_native": STOP, "proof": proof,
                              "modeled_distance_m": distance, "modeled_distance_reduction_m": reduction,
                              "modeled_heading_rad": heading, "modeled_speed_m_s": speed,
                              "modeled_terminal_pass": distance <= .45 and heading <= .15 and speed <= .03,
                              "followup_eligible": proof["admitted"] and reduction >= .10}
                    log.write(json.dumps({"method": method, "kind": "certificate", **result}, allow_nan=False) + "\n")
                    horizons[str(length)] = result
            proposals[method] = {**proposal, "horizons": horizons,
                                 "unevaluated_durations": [length for length in DURATIONS if str(length) not in horizons]}

    # Evaluator coordinates are read only after the last solver and predicted certificate.
    final = maximum + STOP
    stamp = packet["time"] + ages[:final + 1]
    measured = trace["mocap_pos"][departure - 1:departure + final, setup["actor"]["mocap_id"], :2]
    assert measured.shape == (final + 1, 2)
    truth = exact.actor_at(setup["actor"], stamp)
    actor_measurement_error = float(np.max(np.abs(measured - truth)))
    assert actor_measurement_error <= 1e-7
    gap = float(max(0., np.maximum(lo[:final + 1] - measured, measured - hi[:final + 1]).max()))
    assert gap <= 1e-7
    return {"departure_native": departure, "measurement_time_s": packet["time"], "first_track_native": first,
            "root_pose": list(vehicle.body()[:3]), "root_goal_distance_m": distance_at_root,
            "common_standalone_brake": hold, "archived_live_certificate_exact": True,
            "maximum_actor_coverage_gap_m": gap, "actor_measurement_error_m": actor_measurement_error,
            "actuator_reconstruction_error": vehicle.maximum_ctrl_error, "proposals": proposals}


def main():
    assert sys.argv[1:] == ["registered", "screen"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    committed = load(EXP / "v2567_vertical_east_committed_suffix/run.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    replay = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    periodic = load(EXP / "v2361_crossing_periodic_constraint_tube/tube.py")
    native = load(EXP / "v2469_dynamic_native_proposal_binding/run.py")
    modules = committed.reference.modules()
    sys.path.insert(0, str(modules[0].OLD))
    output = OUT / "drive"
    with base.locks():
        manifest = read(OUT / "SOURCE_READBACK.json")["files"]
        for name, sha in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        output.mkdir()
        phases = {phase: evaluate(phase, committed, exact, replay, native, periodic, modules, manifest, output)
                  for phase in EPISODES}
        rows = [data for phase in phases.values() for method, data in phase["proposals"].items()
                if method != "REFERENCE"]
        counts = Counter(row["status"] for row in rows)
        duration_rows = [certificate for row in rows for certificate in row["horizons"].values()]
        result = {"completed": True, "native_query_dispositions": dict(counts),
                  "screened_durations": len(duration_rows),
                  "admitted_durations": sum(row["proof"]["admitted"] for row in duration_rows),
                  "progress_eligible_durations": sum(row["followup_eligible"] for row in duration_rows),
                  "new_physical_steps": 0, "new_formal_assignments": 0, "phases": phases}
        modules[0].pilot.write(output / "RESULT.json", result)


if __name__ == "__main__":
    main()
