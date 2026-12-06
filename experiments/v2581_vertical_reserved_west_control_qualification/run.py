"""Compare the reserved reference at the same three measured west states."""
import gzip
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import EXP, FLOOR, KEY, LATEST, OLD, OUT, PATH, RESERVED, ROOT, STATIC, STOP, TRANSFER, WEST, load


def main():
    assert sys.argv[1:] == ["west-control", "screen"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    knots = load(EXP / "v2566_vertical_stop_knot_partitions/run.py", "west_brake_nodes")
    control, shared = knots.control, knots.control.shared
    dense = load(EXP / "v2390_dense_causal_prospective/run.py")
    fixed = load(EXP / "v2326_global_static_bound_allocator/run_fixed.py")
    fixed.OUT = STATIC
    driver = load(EXP / "v2330_static_terminal_alignment/paired_drive.py")
    axis = load(EXP / "v2547_vertical_dynamic_native_zero/horizontal_axis.py")
    periodic = load(EXP / "v2361_crossing_periodic_constraint_tube/tube.py")
    saved = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    import policy

    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        folder = WEST / KEY / "drive/vehicle"
        setup, tape = (base.read(folder / name) for name in ("SETUP.json", "BODY_COMMANDS.json"))
        task = base.read(TRANSFER / KEY / "TASK.json")
        assert task["path"] == base.read(RESERVED / "TASKS.json")["tasks"]["vertical_offset_corridor"]["path"]
        prior = TRANSFER / KEY / "drive/vehicle"
        with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as old, np.load(
            prior / "NATIVE_TRACE.npz", allow_pickle=False,
        ) as new:
            assert set(old.files) == set(new.files)
            assert all(np.array_equal(old[name][:4315], new[name][:4315]) for name in old.files)
        pairs = (("SENSORS.json.gz", 864), ("CONTACTS.json.gz", 4316))
        for filename, count in pairs:
            with gzip.open(folder / filename, "rt") as old, gzip.open(prior / filename, "rt") as new:
                assert json.load(old)[:count] == json.load(new)[:count]
        assert [row[1:] for row in tape[:4315]] == [row[1:] for row in base.read(prior / "BODY_COMMANDS.json")[:4315]]
        reference = base.read(PATH / "vehicle/BODY_COMMANDS.json")
        physical = base.read(PATH / "RESULT.json")
        with np.load(PATH / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
            PATH / "vehicle/INITIAL_STATE.npz", allow_pickle=False,
        ) as zero:
            q = trace["qpos"]
            assert physical["actual_native"] == len(q) == len(reference) and physical["stop_native"] == STOP
            assert np.allclose(trace["time"], np.arange(1, len(q) + 1) * shared.DT, atol=1e-10, rtol=0.)
            path = shared.poses(np.vstack((zero["state"][1:1 + q.shape[1]], q)))
        old_modes = {row["actual_stopped_native"]: row["modes"] for row in base.read(OLD / "drive/RESULT.json")["roots"]}
        public = {name: setup[name] for name in ("known", "actuator_ids", "limits", "slew_per_second", "dt")}
        prod, field = fixed.ProductionGate(public), policy.Gate(public).footprint
        with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
            packets = json.load(stream)
        with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as data, np.load(
            folder / "INITIAL_STATE.npz", allow_pickle=False,
        ) as zero:
            trace = {name: data[name] for name in ("qpos", "qvel", "ctrl", "time")}
            initial = zero["state"]
        vehicle = saved.SavedVehicle(trace, initial, packets, tape, public)
        vehicle.adapter = exact.exact_adapter(dense.ref, public)
        windows = base.read(LATEST / "drive/RESULT.json")["roots"]
        selected = next(row for row in windows if row.get("methods", {}).get("periodic_history", {}).get(
            "causal_candidates_verified_for_coverage"))
        opened = selected["actual_stopped_native"]
        delays = [wait for wait in selected["methods"]["periodic_history"]["causal_candidates_verified_for_coverage"]
                  if opened + shared.TICKS_PER_SECOND * wait <= len(tape)]
        assert opened == 6515 and (delays[0], delays[(len(delays)-1)//2], delays[-1]) == (4, 9, 15)
        out = OUT / "drive"
        out.mkdir()
        results = []
        for wait in (4, 9, 15):
            tick = opened + shared.TICKS_PER_SECOND * wait
            for command in tape[vehicle.count:tick]:
                vehicle.step(command[1], command[2], command[5])
            packet = packets[tick // 5]
            clock = packet["time"]
            assert tick == vehicle.count == packet["native_tick"] and trace["time"][tick - 1] == clock
            assert np.linalg.norm(trace["qvel"][tick-50:tick, :2], axis=1).max() <= .03
            actor = axis.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
            first, history, fault = control.geometry_screen.phase_history(actor, packets[:tick // 5 + 1])
            stationary = shared.poses(trace["qpos"][tick-1:tick])[0]
            normal_end = len(path) - 1 - STOP
            index = int(np.argmin(np.linalg.norm(path[1:normal_end + 1, :2] - stationary[:2], axis=1))) + 1
            commands = reference[index:]
            ages = np.arange(len(commands) + 1) * shared.DT
            arms = {} if fault else shared.hull(actor, history, clock, ages, periodic, policy.union_belief)
            row = {"actual_stopped_native": tick, "relative_wait_s": wait, "first_tracked_native": first,
                   "tracking_fault": fault, "nearest_reference_native": index, "modes": {}}
            results.append(row)
            bounds = arms.get("periodic_history")
            if bounds is None:
                print(tick, "no periodic forecast", flush=True)
                continue
            root = fixed.live_origin(vehicle, clock)
            cpp_error, start = control.first_equivalence(fixed, exact, public, root, prod, commands[0][1:3])
            row["first_five_and_brake_cpp_error"] = cpp_error
            lo, hi = bounds
            for mode in ("recorded", "modeled_reference"):
                states, controls, integrals, requests, normal = control.route(
                    fixed, exact, public, start, driver, task, commands, mode)
                minima = policy.pose_values(field, states[:, :3]) - shared.GEOMETRY_PADDING
                lower, upper = lo[:len(states)], hi[:len(states)]
                dynamic = policy.motion_tracker.paired_rectangle_clearance(
                    field, states[:, :3], (lower + upper) / 2, (upper - lower) / 2) - shared.PADDING
                refused = np.flatnonzero(np.minimum(minima, dynamic) < FLOOR)
                distance = math.dist(states[-1, :2], task["goal_xy"])
                heading = abs(math.remainder(states[-1, 2] - task["goal_yaw"], math.tau))
                legal = control.legal_state(states, controls, start["last_ctrl"], public)
                arrived = bool(distance <= .45 and heading <= .15 and np.linalg.norm(states[-1, 3:5]) <= .03)
                value = {"terminal_distance_m": distance, "terminal_heading_error_rad": heading, "legal": legal,
                         "predicted_pose_arrival": arrived, "moving_native": normal, "brake_native": STOP,
                         "static_lower_m": float(minima.min()), "actor_lower_m": float(dynamic.min()),
                         "first_margin_refusal_native": int(refused[0]) if len(refused) else None,
                         "qualified_before_truth": False}
                peer = old_modes[tick][mode]
                value["difference_from_original_route"] = {
                    "terminal_distance_m": distance - peer["terminal_distance_m"],
                    "static_lower_m": float(minima.min()) - peer["static_lower_m"],
                    "actor_lower_m": float(dynamic.min()) - peer["actor_lower_m"],
                }
                row["modes"][mode] = value
                if len(refused) or not legal or not arrived:
                    continue
                nodes = knots.capture_nodes(prod, policy, field, bounds, states, controls, integrals, requests, normal, start)
                plans = [knots.partition(nodes, cap) for cap in knots.CAPS]
                partition = next((plan for plan in plans if plan["qualified"]), None)
                reserved_nodes = []
                for node in nodes:
                    y = float(states[node["native"], 1])
                    reserve = float(.08 * np.clip((1.35 - abs(y)) / .70, 0., 1.))
                    reserved_nodes.append({**node, "local_static_reserve_m": reserve,
                        "admitted": node["admitted"] and node["static_lower_m"] >= FLOOR + reserve})
                reserve_plans = [knots.partition(reserved_nodes, cap) for cap in knots.CAPS]
                reserve_partition = next((plan for plan in reserve_plans if plan["qualified"]), None)
                value["reserve_aware_duration_cap_results"] = reserve_plans
                value["reserve_aware_selected_partition"] = reserve_partition
                value.update(brake_summary=knots.summarize(nodes), refusal_runs=knots.refusal_runs(nodes),
                             duration_cap_results=plans, selected_partition=partition,
                             qualified_before_truth=partition is not None)
                (out / f"{tick}_{mode}_BRAKE_NODES.json").write_text(
                    json.dumps({"nominal": nodes, "reserve_aware": reserved_nodes}, allow_nan=False) + "\n")
                if partition is not None:
                    file = out / f"{tick}_{mode}_MODELED_PLAN.npz"
                    np.savez_compressed(file, states=states, controls=controls, requests=requests, integrals=integrals,
                                        actor_lower=lower, actor_upper=upper)
                    value["plan_sha256"] = hashlib.sha256(file.read_bytes()).hexdigest()
            # Actor truth enters only after both modeled modes select their brake partitions.
            truth = exact.actor_at(setup["actor"], clock + ages)
            gap = float(max(0., np.maximum(lo - truth, truth - hi).max()))
            row["actor_coverage_gap_m"] = gap
            for mode in row["modes"].values():
                mode["qualified"] = mode["qualified_before_truth"] and gap <= 1e-7
                mode["eligible_for_real_followup"] = bool(mode["qualified"] and mode.get("reserve_aware_selected_partition"))
            print(tick, row, flush=True)
        (out / "RESULT.json").write_text(json.dumps({"passed": True, "roots": results,
            "maximum_source_controller_reconstruction_error": vehicle.maximum_ctrl_error,
            "matched_new_route_approach_native": 4315,
            "new_physical_steps": 0, "new_formal_outcomes": 0}, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
