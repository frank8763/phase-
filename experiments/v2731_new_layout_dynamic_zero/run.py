"""Check the registered dynamic model and unchanged public-strip stop."""
import hashlib
import math
import os
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP, OUT, ROOT, load


def main():
    label, stage = sys.argv[1:]
    key = label.replace("-", "_")
    assert stage == "measure" and os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    driver = load(EXP / "v2330_static_terminal_alignment/paired_drive.py")
    dense = load(EXP / "v2390_dense_causal_prospective/run.py")
    fixed = load(EXP / "v2326_global_static_bound_allocator/run_fixed.py")
    scene = load(EXP / "v2706_north_dynamic_native_zero/scene.py", "phase_v2731_dynamic_scene")
    steering = load(EXP / "v2531_heldout_dynamic_steering_gate/steering_certificate.py")
    guard = load(EXP / "v2305_crossing_brake/screen.py")
    from policy import motion_tracker

    scope = OUT / key
    task, known, strip = (base.read(scope / name) for name in ("TASK.json", "PUBLIC_MAP.json", "PUBLIC_STRIP.json"))
    drive = scope / "REFERENCE/drive"
    drive.mkdir(parents=True)
    with base.locks():
        assert all(driver.pilot.sha(ROOT / name) == digest for name, digest in base.read(OUT / "SOURCE_READBACK.json")["files"].items())
        vehicle, changes = scene.make_vehicle(driver, drive, task, known)
        setup = base.read(vehicle.out / "SETUP.json")
        packet = vehicle.scan()
        assert packet["native_tick"] == 0 and np.allclose(packet["xy"], task["start_xy"], rtol=0., atol=1e-8)
        assert abs(math.remainder(vehicle.body()[2] - task["start_yaw"], math.tau)) <= 1e-8
        stats = vehicle.finish()
        assert stats["actual_native"] == stats["fully_recorded_native"] == stats["bad_contacts"] == 0
        assert stats["minimum_actual_clearance_m"] >= .15 and stats["minimum_self_margin_m"] >= -1.e-10
        actor = setup["actor"]
        actual = vehicle.d.mocap_pos[actor["mocap_id"], :2]
        expected = np.asarray(task["actor"]["anchor_xy"]) + np.asarray(task["actor"]["axis_xy"]) * task["actor"]["amplitude_m"] * math.sin(task["phase"])
        error = float(np.max(abs(actual - expected)))
        assert error <= 1e-8 and np.all(actual >= strip["lo_xy"]) and np.all(actual <= strip["hi_xy"])
        for gid, _, row in changes:
            assert np.array_equal(vehicle.m.geom_pos[gid, :2], row[:2])
            assert np.array_equal(vehicle.m.geom_size[gid, :2], row[2:])

        from sensor_model import corrupt
        from phase14_sensor_utils import get_lidar_features

        sensor = SimpleNamespace(robot_xy=np.asarray(packet["xy"], np.float32), robot_yaw=packet["yaw"],
                                 map_min=-5., map_max=5., rect_obstacles=np.asarray(known["known_rectangles"], np.float32),
                                 circle_obstacles=np.asarray([*known["known_circles"], [*actual, actor["radius_m"]]], np.float32))
        raw = get_lidar_features(sensor, num_rays=32, max_range=3.)
        ranges = corrupt(raw, setup["seed"], setup["noise"]["lidar_call"], "lidar", 3.) * 3
        assert np.array_equal(ranges, packet["ranges"]) and np.array_equal(raw, packet["raw_lidar"])

        public = {name: setup[name] for name in ("known", "limits", "slew_per_second", "actuator_ids", "dt")}
        gate = dense.ref.GATES["RP-CCR-AXIS"](public)
        model = fixed.ProductionGate(public)
        shape = (2301, 1, 2)
        forecast = {"lo": np.broadcast_to(strip["lo_xy"], shape), "hi": np.broadcast_to(strip["hi_xy"], shape), "tracked_at_s": 0.}
        geometry = SimpleNamespace(GEOMETRY=guard, motion_tracker=motion_tracker)
        stop, *_ = steering.evaluate(model, fixed.live_origin(vehicle, 0.), (0., 0.), gate, geometry, forecast)
        assert stop["stop_native"] == 2200 and stop["required_m"] == .24353421020226934
        driver.pilot.write(drive / "RESULT.json", {
            "passed": stop["admitted"], "condition": key, "layout": task["layout_id"],
            "initial_actual_clearance_m": stats["minimum_actual_clearance_m"], "static_geometry_count": len(changes),
            "initial_noisy_packet_independently_reconstructed": True, "model_sha256": setup["model_sha256"],
            "actual_mocap_error_m": error, "full_stop": stop, "public_strip": strip,
            "initial_scan_sha256": hashlib.sha256(base.record.transport.encoded(packet)).hexdigest(),
            "new_physical_steps": 0, "new_formal_outcomes": 0,
        })


if __name__ == "__main__":
    main()
