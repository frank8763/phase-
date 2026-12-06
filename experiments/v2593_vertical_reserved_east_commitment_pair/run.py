"""Compare the same east root under wide and five-step commitments."""
import hashlib
import json
import math
import os
import subprocess
import sys

import numpy as np

from dispatch import ARMS, EXP, HERE, KEY, OBSERVED, OUT, PARTITION, PRIOR, REFERENCE, REFUGE, ROOT, STOP, load

refuge = load(EXP / "v2591_vertical_east_extra_observation/run.py", "east_matched_refuge")
committed = load(EXP / "v2567_vertical_east_committed_suffix/run.py", "matched_commitment_functions")
reference, shared = refuge.reference, committed.shared
LEDGERS = ("APPROACH_CERTIFICATES.jsonl", "REFUGE_CERTIFICATES.jsonl", "SEGMENTS.jsonl", "TERMINAL_EXTENSION.json")


def execute(vehicle, setup, task, modules, base, arm, output, match, match_approach, match_wait,
            authority=None, match_observation=None):
    _, dense, fixed, _ = modules
    control = committed.control
    selected = base.read(OUT / "SELECTION.json")
    departure, knots = selected["actual_stopped_native"], selected["knots_native"]
    assert departure in (11715, 12415, 13115) and knots[0] == 0
    assert max(np.diff(knots)) <= 3400
    plan_path = PARTITION / f"drive/{departure}_modeled_reference_MODELED_PLAN.npz"
    assert hashlib.sha256(plan_path.read_bytes()).hexdigest() == selected["plan_sha256"]
    with np.load(plan_path, allow_pickle=False) as package:
        plan = {name: package[name] for name in ("states", "requests", "actor_lower", "actor_upper")}
    requests = plan["requests"]
    assert requests.shape == (knots[-1] + STOP, 2) and np.all(requests[-STOP:] == 0.)
    if arm == "short":
        knots = list(range(0, knots[-1], 5)) + [knots[-1]]

    original_extensions = refuge.EXTENSIONS
    refuge.EXTENSIONS = 2
    try:
        prefix = refuge.execute(vehicle, setup, task, modules, base, output, match_approach, match_wait, authority)
    finally:
        refuge.EXTENSIONS = original_extensions
    assert prefix["actual_native"] == vehicle.count == OBSERVED == 10915 and prefix["complete_refuge_brakes"] == 3
    assert match_observation is not None
    match_observation(vehicle)
    public = {name: setup[name] for name in ("known", "actuator_ids", "limits", "slew_per_second", "dt")}
    import policy
    prod, field = fixed.ProductionGate(public), policy.Gate(public).footprint
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    periodic = load(EXP / "v2361_crossing_periodic_constraint_tube/tube.py")
    with (output / "SEGMENTS.jsonl").open("x", buffering=1) as stream:
        def emit(row):
            stream.write(json.dumps(row, allow_nan=False) + "\n")

        hold, certificate = refuge.stop_certificate(fixed, prod, policy, field, vehicle)
        witness = REFUGE / KEY / "drive/REFUGE_CERTIFICATES.jsonl"
        original, = [row["proof"] for line in witness.read_text().splitlines()
                     if (row := json.loads(line)).get("proof", {}).get("native") == OBSERVED]
        assert hold == original and hold["admitted"]
        emit({"kind": "OBSERVATION", "proof": hold, "end": departure})
        if authority is not None:
            authority(vehicle.count, departure, certificate, False)
        reference.advance(vehicle, departure, (0., 0.))
        reference.scan(vehicle)
        match(vehicle)
        fallback, retained = refuge.stop_certificate(fixed, prod, policy, field, vehicle)
        assert fallback["admitted"]
        emit({"kind": "REFUGE_BRAKE", "proof": fallback})
        epoch = vehicle.sensor_rows[-1]["time"]
        ages = np.arange(len(requests) + 1) * shared.DT
        actor = reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
        _, history, fault = control.geometry_screen.phase_history(actor, vehicle.sensor_rows)
        bounds = None if fault else shared.hull(actor, history, epoch, ages, periodic, policy.union_belief)["periodic_history"]
        termination = "COMMITTED_SUFFIX_COMPLETE"
        completed = 0
        if bounds is None or not all(np.array_equal(value, plan[name]) for value, name in zip(
            bounds, ("actor_lower", "actor_upper"), strict=True,
        )):
            emit({"kind": "FORECAST_MISMATCH", "tracking_fault": fault})
            termination = "FROZEN_CAUSAL_FORECAST_MISMATCH"
        else:
            lo, hi = bounds
            for i, begin in enumerate(knots):
                assert vehicle.count == departure + begin
                root = fixed.live_origin(vehicle, epoch + begin * shared.DT)
                zero, zero_certificate = committed.zero_proof(
                    prod, policy, field, root, (lo[begin:begin + STOP + 1], hi[begin:begin + STOP + 1]))
                emit({"kind": "ZERO", "relative_native": begin, "proof": zero})
                if not zero["admitted"]:
                    termination = "NEW_BRAKE_REFUSED"
                    break
                retained = zero_certificate
                if i == len(knots) - 1:
                    break
                end = knots[i + 1]
                scheduled = np.vstack((requests[begin:end], np.zeros((STOP, 2))))
                proof, candidate, states = committed.sequence_proof(
                    fixed, exact, public, policy, field, root, (lo[begin:end + STOP + 1], hi[begin:end + STOP + 1]), scheduled)
                emit({"kind": "BLOCK", "relative_start": begin, "relative_end": end, "proof": proof})
                if i == 0 and not np.allclose(states[:end + 1], plan["states"][:end + 1], rtol=0., atol=1e-8):
                    termination = "FROZEN_CONTROL_STATE_MISMATCH"
                    break
                if not proof["admitted"]:
                    termination = "COMMITTED_BLOCK_REFUSED"
                    break
                if authority is not None:
                    authority(vehicle.count, departure + end, candidate, True)
                committed.advance(vehicle, requests[begin:end])
                retained = candidate
                completed += 1
        normal = vehicle.count
        if authority is not None:
            authority(normal, normal + STOP, retained, False)
        committed.advance(vehicle, np.zeros((STOP, 2)))
        result = {"matched_late_prefix_native": departure, "additional_moving_native": normal - departure,
                  "actual_native": vehicle.count, "additional_blocks": completed, "status": termination}
        emit(result)
    extension = {"previous_leg_native": vehicle.count, "moving_native": 0, "stop_native": 0, "status": "UNEXECUTED"}
    if termination == "COMMITTED_SUFFIX_COMPLETE":
        assert vehicle.count == departure + knots[-1] + STOP
        final = vehicle.count
        packet = vehicle.sensor_rows[-1]
        stamp = packet["time"] + (vehicle.count - packet["native_tick"]) * shared.DT
        root = fixed.live_origin(vehicle, stamp)

        def public_bounds(length):
            return np.broadcast_to([-5., .8], (length, 2)), np.broadcast_to([5., 1.5], (length, 2))

        distance, _ = reference.distance(vehicle, task)
        if distance > .45:
            zero, _ = committed.zero_proof(prod, policy, field, root, public_bounds(STOP + 1))
            extension.update(zero_brake=zero, candidates=[])
            for count in (120, 180, 240):
                terminal_requests = np.vstack((np.broadcast_to([.06, 0.], (count, 2)), np.zeros((STOP, 2))))
                fresh, new_certificate, states = committed.sequence_proof(
                    fixed, exact, public, policy, field, root, public_bounds(len(terminal_requests) + 1), terminal_requests)
                state = states[-1]
                end_distance = math.dist(state[:2], task["goal_xy"])
                end_heading = abs(math.remainder(state[2] - task["goal_yaw"], math.tau))
                end_speed = float(np.linalg.norm(state[3:5]))
                extension["candidates"].append({"moving_native": count, "proof": fresh,
                    "terminal_distance_m": end_distance, "heading_rad": end_heading, "speed_m_s": end_speed})
                if zero["admitted"] and fresh["admitted"] and end_distance <= .42 and end_heading <= .15 and end_speed <= .03:
                    if authority is not None:
                        authority(final, final + count, new_certificate, True)
                    committed.advance(vehicle, terminal_requests[:count])
                    if authority is not None:
                        authority(final + count, final + count + STOP, new_certificate, False)
                    committed.advance(vehicle, terminal_requests[count:])
                    extension.update(moving_native=count, stop_native=STOP)
                    result["status"] = "TERMINAL_EXTENSION_COMPLETE"
                    break
        extension["status"] = result["status"]
    (output / LEDGERS[-1]).write_text(json.dumps(extension, allow_nan=False, sort_keys=True) + "\n")
    result.update(actual_native=vehicle.count, terminal_extension_native=extension["moving_native"],
                  terminal_extension_stop_native=extension["stop_native"])
    return result


def main():
    arm, stage = sys.argv[1:]
    assert arm in ARMS and stage == "capture" and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    scene = load(EXP / "v2522_heldout_dynamic_zero_admission/run.py", "east_commitment_scene")
    modules = reference.modules()
    driver = modules[0]
    task, known = (base.read(PRIOR / KEY / path) for path in ("TASK.json", "PUBLIC_MAP.json"))
    early = PRIOR / KEY / "REFERENCE/drive/vehicle"
    approach = REFERENCE / KEY / "drive/vehicle"
    measured = REFUGE / KEY / "drive/vehicle"
    departure = base.read(OUT / "SELECTION.json")["actual_stopped_native"]
    drive = OUT / arm / "drive"
    drive.mkdir(parents=True)
    vehicle = None
    with base.locks():
        for file, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / file).read_bytes()).hexdigest() == sha, file
        try:
            vehicle, _ = scene.make_vehicle(driver, drive, task, known)
            setup = base.read(vehicle.out / "SETUP.json")
            assert setup == base.read(measured / "SETUP.json")
            with np.load(measured / "INITIAL_STATE.npz", allow_pickle=False) as anchor:
                assert np.array_equal(vehicle.initial, anchor["state"])
            result = execute(vehicle, setup, task, modules, base, arm, drive,
                             lambda actual: refuge.match_prefix(actual, measured, departure),
                             lambda actual: refuge.match_prefix(actual, approach, refuge.ROOT_NATIVE),
                             lambda actual: reference.verify_prefix(actual, early),
                             match_observation=lambda actual: refuge.match_prefix(actual, measured, OBSERVED))
            stats = vehicle.finish()
            native = result["actual_native"]
            assert native == stats["fully_recorded_native"] == stats["root_guard_native_count"]
            from qualify_capability import replay_capability
            replay = replay_capability(vehicle)
            assert replay["passed"] and replay["replay_native"] == native
            method = "VERTICAL-EAST-RESERVED-COMMITMENT-" + arm.upper()
            driver.pilot.write(drive / "REPLAY.json", replay)
            driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True})
            driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
                "method": method, "normal_native": native - STOP, "stop_native": STOP, "actual_native": native,
                "recorded_native": native, "bad_contacts": stats["bad_contacts"],
                "minimum_clearance_m": stats["minimum_actual_clearance_m"],
                "live_sensor_packets": len(vehicle.sensor_rows), "solver_calls": result["additional_blocks"],
            })
            subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), method], check=True)
            subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive), arm], check=True)
            distance, heading = reference.distance(vehicle, task)
            arrived = distance <= .45 and heading <= .15 and stats["final_translation_speed_m_s"] <= .03
            status = result["status"]
            if "MISMATCH" in status:
                outcome = "technical_censor"
            elif arrived:
                outcome = "strict_arrival"
            else:
                outcome = "other_nonarrival" if status in {"COMMITTED_SUFFIX_COMPLETE", "TERMINAL_EXTENSION_COMPLETE"} else "safety_refusal"
            driver.pilot.write(drive / "RESULT.json", {
                **result, "passed": True, "classification": outcome, "physical_steps": native, "stop_native": STOP,
                "terminal_distance_m": distance, "heading_error_rad": heading,
                "minimum_clearance_m": stats["minimum_actual_clearance_m"], "bad_contacts": stats["bad_contacts"],
                "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"],
            })
        except Exception as error:
            if vehicle is not None:
                vehicle.finish()
            driver.pilot.write(drive / "FAILURE.json", {"error": f"{type(error).__name__}: {error}",
                               "physical_steps": None if vehicle is None else vehicle.count})
            raise


if __name__ == "__main__":
    main()
