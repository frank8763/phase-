"""Execute a live native continuation and retain the complete braking authority."""
import hashlib
import json
import math
import os
import subprocess
import sys

import numpy as np

from dispatch import ARMS, EXP, GEOMETRY, HERE, MAP, OUT, PARENT, ROOT, ROOTS, SCREEN, TRANSFER, load


STOP = 2200
DURATIONS = (800, 400, 160, 80, 5)
MOTION_CAP = 24000
DECISION_CAP = 96


def scoped(folder, filename):
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(folder / "dispatch.py")
        return load(folder / filename, f"v2666_{folder.name}_{filename}")
    finally:
        sys.modules["dispatch"] = previous


def write(stream, row):
    stream.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")


def identity(packet):
    measurement = {key: packet[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")}
    return hashlib.sha256(json.dumps(measurement, sort_keys=True, allow_nan=False).encode()).hexdigest()


def pose_reached(pose, task):
    return (math.dist(pose[:2], task["goal_xy"]) <= .45
            and abs(math.remainder(pose[2] - task["goal_yaw"], math.tau)) <= .15)


def live_query(driver, method, public, manifest, directory):
    qualifier = scoped(EXP / "v2644_staggered_signed_native_entry", "run.py")
    qualifier.GRID = MAP
    native = scoped(EXP / "v2469_dynamic_native_proposal_binding", "run.py")
    inputs = directory / "inputs"
    inputs.mkdir(parents=True)
    (inputs / "SETUP.json").write_text(json.dumps(public, sort_keys=True) + "\n")

    def query(vehicle, packet, task):
        view = native.ControllerView(vehicle, packet, inputs)
        try:
            if method == "RPP":
                return qualifier.rpp(driver, view, task, manifest, directory)
            if method == "DWA":
                return qualifier.dwa(driver, view, task, manifest, True)
            return qualifier.mppi(driver, view, task, manifest, directory)
        except (AssertionError, RuntimeError, OSError, ValueError) as error:
            return {"technical_error": f"{type(error).__name__}: {error}"}

    return query


def select(query, method, vehicle, task, packet, origin, bounds, worker, fixed, policy, field, public, remaining, stream):
    distance = math.dist(vehicle.body()[:2], task["goal_xy"])
    brake = np.zeros((STOP, 2))
    tested = False
    for attempt in range(12 if method == "MPPI" else 1):
        response = query(vehicle, packet, task, attempt)
        if "technical_error" in response or "status" not in response:
            return None, "technical_censor", "native_query_error"
        pair = response.get("command")
        if (response["status"] != 0 or not pair or not all(map(math.isfinite, pair))
                or not (.005 <= pair[0] <= .10000001 and abs(pair[1]) <= pair[0] / 1.32 + 1e-8)):
            continue
        speed = min(.1, pair[0])
        pair = [speed, float(np.clip(pair[1], -speed / 1.32, speed / 1.32))]
        for duration in DURATIONS:
            if duration > remaining:
                continue
            commands = np.vstack((np.broadcast_to(pair, (duration, 2)), brake))
            span = len(commands) + 1
            try:
                proof, authority, predicted = worker.committed.sequence_proof(
                    fixed, worker.exact, public, policy, field, origin, (bounds[0][:span], bounds[1][:span]), commands)
            except (AssertionError, RuntimeError, ValueError) as error:
                write(stream, {"kind": "proof_error", "attempt": attempt, "native": vehicle.count,
                               "error": f"{type(error).__name__}: {error}"})
                return None, "technical_censor", "candidate_proof_error"
            terminal = pose_reached(predicted[-1], task)
            progress = distance - math.dist(predicted[-1, :2], task["goal_xy"])
            evidence = {"attempt": attempt, "motion_native": duration, "command": pair,
                        "goal_progress_m": progress, "predicted_goal": terminal, "proof": proof}
            write(stream, {"kind": "candidate", "native": vehicle.count, **evidence})
            tested |= not proof["admitted"] and progress >= .005
            if proof["admitted"] and progress >= .005:
                return (evidence, authority, commands[:duration]), None, None
    if tested:
        return None, "safety_refusal", "no_admitted_native_progress"
    return None, "other_nonarrival", "no_forward_progress_reply"


def execute(vehicle, setup, modules, journal, phase, method, worker, query, authority=None):
    import policy

    _, dense, fixed, _ = modules
    committed = worker.committed
    public = worker.public_setup(setup)
    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    gate, field = fixed.ProductionGate(public), policy.Gate(public).footprint
    expected = worker.read(SCREEN / "drive/RESULT.json")["phases"][phase]
    task = worker.read(GEOMETRY / "drive/RESULT.json")["phases"][phase]["forward_search"]["task"]
    path = np.asarray(task["path"])
    assert len(path) >= 2
    seen, cursor, moved = 0, 0, 0
    observations = []
    retained = None
    status, reason = "other_nonarrival", "decision_budget"

    def apply(commands, certificate):
        if authority is not None:
            authority(vehicle.count, vehicle.count + len(commands), certificate)
        committed.advance(vehicle, commands)

    with journal.open("x", buffering=1) as stream:
        for decision in range(DECISION_CAP):
            packet = vehicle.sensor_rows[-1]
            start = vehicle.count
            assert packet["native_tick"] == start
            try:
                for sample in vehicle.sensor_rows[seen:]:
                    actor.observe({key: sample[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")})
                    state = actor.axis_gate.estimate
                    if state is not None and sample["native_tick"] % 50 == 0:
                        cells = np.asarray(state["outer_state_cells"])
                        observations.append((sample["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))
                seen = len(vehicle.sensor_rows)
                ages = np.arange(DURATIONS[0] + STOP + 1) * committed.shared.DT
                bounds = committed.shared.hull(actor, observations, packet["time"], ages, worker.periodic,
                                               policy.union_belief)["periodic_history"]
            except (AssertionError, RuntimeError, ValueError):
                bounds = None
            if bounds is None:
                status, reason = "technical_censor", "causal_envelope_unavailable"
                break
            root = fixed.live_origin(vehicle, packet["time"])
            try:
                hold, fallback = committed.zero_proof(gate, policy, field, root,
                                                       (bounds[0][:STOP + 1], bounds[1][:STOP + 1]))
            except (AssertionError, RuntimeError, ValueError) as error:
                write(stream, {"kind": "proof_error", "native": start, "error": f"{type(error).__name__}: {error}"})
                status, reason = "technical_censor", "standalone_brake_proof_error"
                break
            write(stream, {"kind": "hold", "proof": hold})
            if decision == 0:
                assert hold == expected["standalone_brake"] and hold["admitted"]
            if not hold["admitted"]:
                status, reason = "safety_refusal", "standalone_brake_refused"
                break
            retained = fallback
            if pose_reached(fallback[1][-1], task):
                reason = "predicted_goal_brake"
                break
            if moved >= MOTION_CAP:
                reason = "motion_budget"
                break
            if decision:
                x, y, yaw, *_ = vehicle.body()
                rear = [x - .3 * math.cos(yaw), y - .3 * math.sin(yaw)]
                cursor += int(np.argmin(np.linalg.norm(path[cursor:, :2] - rear, axis=1)))
                cursor = min(cursor, len(path) - 2)
            route = task["path"][cursor:]
            proposal_task = {**task, "path": route, "leg": route, "cursor": cursor}
            selected, failed, cause = select(query, method, vehicle, proposal_task, packet, root, bounds,
                                             worker, fixed, policy, field, public, MOTION_CAP - moved, stream)
            if selected is None:
                status, reason = failed, cause
                break
            evidence, retained, commands = selected
            write(stream, {"kind": "motion", "native": start, "route_index": cursor, **evidence})
            apply(commands, retained)
            moved += len(commands)
            if evidence["predicted_goal"]:
                reason = "predicted_goal_after_motion"
                break
        assert retained is not None
        assert retained[0] + len(retained[1]) - 1 == vehicle.count + STOP
        apply(np.zeros((STOP, 2)), retained)
        outcome = {"classification": status, "termination": reason,
                   "motion_native": moved, "stop_native": STOP}
        write(stream, {"kind": "terminal", **outcome})
    return outcome


def capture(drive, phase, method, runner, modules, manifest):
    driver = modules[0]
    worker = runner.worker
    refuge = worker.prefix.refuge_for(phase)
    folder = PARENT / f"{phase}-rp-ccr/drive/vehicle"
    setup = runner.read(folder / "SETUP.json")
    common = runner.common.physical
    entry = common.PRIOR / common.scope_for(phase)
    task, known = (runner.read(entry / name) for name in ("TASK.json", "PUBLIC_MAP.json"))
    target = runner.read(GEOMETRY / "drive/RESULT.json")["phases"][phase]["forward_search"]["task"]
    assert task["goal_xy"] == target["goal_xy"] and task["goal_yaw"] == target["goal_yaw"]
    scene = scoped(EXP / "v2522_heldout_dynamic_zero_admission", "run.py")
    commands = runner.read(folder / "BODY_COMMANDS.json")
    prefix = ROOTS[phase]
    assert len(commands) == prefix
    expected_map = runner.read(MAP / "drive/RESULT.json")["frontends"][phase].get(method)
    solve = live_query(driver, method, worker.public_setup(setup), manifest, drive / "SOLVER")
    vehicle = None
    stats = None
    queries = 0
    try:
        vehicle, _ = scene.make_vehicle(driver, drive, task, known)
        assert runner.read(vehicle.out / "SETUP.json") == setup
        with np.load(folder / "INITIAL_STATE.npz", allow_pickle=False) as initial:
            assert np.array_equal(vehicle.initial, initial["state"])
        runner.reproduce(vehicle, commands)
        refuge.match_prefix(vehicle, folder, prefix)
        assert [row[1:] for row in vehicle.commands] == [row[1:] for row in commands]
        with (drive / "NATIVE_REPLIES.jsonl").open("x", buffering=1) as stream:
            def query(vehicle, packet, route, attempt):
                nonlocal queries
                result = solve(vehicle, packet, route)
                if expected_map and vehicle.count == prefix and "costmap_sha256" in result:
                    if result["costmap_sha256"] != expected_map["correct_costmap_sha256"]:
                        result["technical_error"] = "first_live_costmap_differs_from_bound_saved_frame"
                write(stream, {"native": vehicle.count, "attempt": attempt, "route_index": route["cursor"],
                               "observation_sha256": identity(packet), "response": result})
                queries += 1
                return result

            outcome = execute(vehicle, setup, modules, drive / "TRACKING_BLOCKS.jsonl", phase, method, worker, query)
        stats = vehicle.finish()
        steps = prefix + outcome["motion_native"] + STOP
        assert steps == stats["fully_recorded_native"] == stats["root_guard_native_count"]
        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == steps
        driver.pilot.write(drive / "REPLAY.json", replay)
        driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True})
        method_id = f"NATIVE-FORWARD-{phase.upper()}-{method}"
        driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
            "method": method_id, "actual_native": steps, "recorded_native": steps, "stop_native": STOP,
            "normal_native": steps - STOP, "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "solver_calls": queries,
            "live_sensor_packets": len(vehicle.sensor_rows)})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), method_id], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive), phase, method], check=True)
        distance, heading = refuge.reference.distance(vehicle, task)
        speed = stats["final_translation_speed_m_s"]
        if distance <= .45 and heading <= .15 and speed <= .03 and outcome["classification"] != "technical_censor":
            outcome["classification"] = "strict_arrival"
        driver.pilot.write(drive / "RESULT.json", {
            **outcome, "phase": phase, "method": method, "passed": True, "physical_steps": steps,
            "matched_prefix_native": prefix, "solver_calls": queries, "terminal_distance_m": distance,
            "terminal_heading_error_rad": heading, "terminal_speed_m_s": speed,
            "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"], "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "new_formal_assignments": 0})
    except Exception as error:
        if vehicle is not None and stats is None:
            vehicle.finish()
        driver.pilot.write(drive / "FAILURE.json", {"error": f"{type(error).__name__}: {error}",
                           "physical_steps": None if vehicle is None else vehicle.count})
        raise


def main():
    label, stage = sys.argv[1:]
    phase, method = ARMS[label]
    assert stage == "capture" and os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for path, sha in manifest.items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha, path
        runner = scoped(EXP / TRANSFER.name, "engine.py").engine(phase)
        sys.modules["dispatch"] = runner.common.physical
        modules = runner.committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        drive = OUT / label / "drive"
        drive.mkdir(parents=True)
        capture(drive, phase, method, runner, modules, manifest)


if __name__ == "__main__":
    main()
