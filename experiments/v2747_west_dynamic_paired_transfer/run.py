"""Execute the frozen V2719 policy on the registered west layout."""
import hashlib
import os
import subprocess
import sys
from types import SimpleNamespace

from dispatch import ANCHORS, ARMS, EXP, GRID, HERE, OUT, ROOT, ROOT_TICKS, STRIP, ZERO, load


reference = load(EXP / "v2719_north_mid_commitment/run.py", "phase_v2747_comparison")
axis = load(EXP / "v2734_east_dynamic_paired_transfer/axis.py", "phase_v2747_fixed_world_x")
reference.STRIP = (-STRIP["hi_xy"][0], -STRIP["lo_xy"][0])
STOP, execute = reference.STOP, reference.execute
tape, scoped, stopped, public_task = reference.tape, reference.scoped, reference.stopped, reference.public_task


def modules():
    static, capture, worker, environment = reference.modules()
    static.GRID = GRID
    worker.committed.reference.rotate.HorizontalGate = axis.FixedXAxisGate
    shared = worker.committed.shared
    axis.configure_strip(shared, STRIP)
    aligned = SimpleNamespace(hull=shared.hull)
    shared.hull = lambda *args: axis.world_hulls(aligned, *args)
    return static, capture, worker, environment


def main():
    label, stage = sys.argv[1:]
    phase, method = ARMS[label]
    assert stage == "capture" and os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        drive = OUT / label / "drive"
        drive.mkdir(parents=True)
        vehicle, stats = None, None
        try:
            proof = base.read(OUT / "SOURCE_READBACK.json")
            manifest = proof["files"]
            for name, digest in manifest.items():
                assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
            static, capture, worker, environment = modules()
            driver = environment[0]
            scene = load(EXP / "v2706_north_dynamic_native_zero/scene.py", "phase_v2747_bound_scene")
            anchor = ANCHORS[phase]
            task_path = ZERO / phase / "TASK.json"
            task, known = base.read(task_path), base.read(ZERO / phase / "PUBLIC_MAP.json")
            assert base.read(ZERO / phase / "PUBLIC_STRIP.json") == STRIP and task["actor"]["axis_xy"] == [0., 1.]
            vehicle, _ = scene.make_vehicle(driver, drive, task, known)
            setup = base.read(vehicle.out / "SETUP.json")
            assert setup == base.read(anchor / "vehicle/SETUP.json")
            reference.reproduce(vehicle, anchor, ROOT_TICKS[phase], worker.committed.reference)
            public = {key: setup[key] for key in reference.PUBLIC_KEYS}
            proposer = "RP-CCR" if method == "RP-CCR-AXIS" else method
            solve = static.live_query(driver, environment[2], proposer, public, manifest, drive / "SOLVER")
            calls = 0
            with (drive / "NATIVE_REPLIES.jsonl").open("x", buffering=1) as stream:
                def query(plant, packet, route, attempt):
                    nonlocal calls
                    response = solve(plant, packet, route)
                    calls += 1
                    capture.write(stream, {"native": plant.count, "attempt": attempt, "route_index": route["cursor"],
                                           "observation_sha256": capture.identity(packet), "response": response})
                    return response

                outcome = execute(vehicle, setup, public_task(task_path), environment, worker, capture, method,
                                  drive / "DECISIONS.jsonl", query)
            stats = vehicle.finish()
            count = outcome["physical_steps"]
            assert count == stats["fully_recorded_native"] == stats["root_guard_native_count"] and stats["bad_contacts"] == 0
            from qualify_capability import replay_capability

            replay = replay_capability(vehicle)
            assert replay["passed"] and replay["replay_native"] == count and replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
            method_id = f"WEST-PAIRED-{phase.upper()}-{method}"
            driver.pilot.write(drive / "REPLAY.json", replay)
            driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True, "commit": proof["commit"]})
            driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
                "method": method_id, "actual_native": count, "recorded_native": count, "stop_native": STOP,
                "normal_native": count - STOP, "bad_contacts": stats["bad_contacts"], "solver_calls": calls,
                "live_sensor_packets": len(vehicle.sensor_rows), "minimum_clearance_m": stats["minimum_actual_clearance_m"],
            })
            subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), method_id], check=True)
            subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive), phase, method], check=True)
            distance, heading = worker.committed.reference.distance(vehicle, task)
            speed = stats["final_translation_speed_m_s"]
            assert speed <= .03
            if distance <= .45 and heading <= .15 and outcome["classification"] != "technical_censor":
                outcome["classification"] = "strict_arrival"
            driver.pilot.write(drive / "RESULT.json", {
                **outcome, "phase": phase, "method": method, "passed": True, "matched_prefix_native": ROOT_TICKS[phase],
                "terminal_distance_m": distance, "terminal_heading_error_rad": heading, "terminal_speed_m_s": speed,
                "minimum_clearance_m": stats["minimum_actual_clearance_m"], "bad_contacts": 0,
                "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"], "solver_calls": calls,
            })
        except Exception as error:
            base.record.save(drive / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "physical_steps": 0 if vehicle is None else vehicle.count,
            }))
            if vehicle is not None and stats is None:
                vehicle.finish()
            raise


if __name__ == "__main__":
    main()
