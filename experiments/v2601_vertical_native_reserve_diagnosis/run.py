"""Recreate the red reserve witness and a positive control from archived states."""
import hashlib
import os
import sys

import numpy as np

from dispatch import EXP, OUT, ROOT, TRIALS, load, physical


def main():
    assert sys.argv[1:] == ["saved", "diagnose"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    sys.modules["dispatch"] = physical  # Resolve the frozen runner against its original scope.
    runner = load(EXP / "v2599_vertical_native_matched_commitment/run.py")
    prefix = runner.prefix
    refuge = prefix.refuge_for("west")
    modules = refuge.reference.modules()
    driver, dense, _, _ = modules
    import policy

    def characterize(arm):
        scope = physical.OUT / arm / "drive"
        folder = scope / "vehicle"
        setup = runner.read(folder / "SETUP.json")
        vehicle, trace, _, _, commands, contacts = prefix.recorded_vehicle(folder, setup, dense)
        phase, method = physical.ARMS[arm]
        comparator, departure, _ = physical.EPISODES[phase]
        for command in commands[:departure]:
            if vehicle.count % 5 == 0:
                vehicle.scan()
            vehicle.step(command[1], command[2], command[5])
        packet = vehicle.scan()
        prefix.match_recorded(vehicle, trace, contacts, comparator / "vehicle", departure, True)
        assert packet["time"] == trace["time"][departure - 1]
        saved = runner.read(scope / "DECISION.json")
        decision, certificate = runner.decision(vehicle, setup, modules, refuge, phase, method, saved["query"])
        assert decision == {key: saved[key] for key in decision} and decision["advance_native"] == physical.BLOCK
        origin, predicted, tube, minimum = certificate
        assert origin == departure and departure + len(predicted) - 1 == len(trace["qpos"])
        pose = runner.committed.shared.poses(trace["qpos"][departure - 1:])
        assert np.allclose(pose[0], predicted[0], rtol=0., atol=1e-10)
        yaw = pose[:, 2] - predicted[:, 2]
        angle = abs(np.arctan2(np.sin(yaw), np.cos(yaw)))
        position = np.linalg.norm(pose[:, :2] - predicted[:, :2], axis=1)
        heading = np.hypot(.44, .375) * angle
        field = policy.Gate(setup).footprint
        lower, upper = (tube[key][:, 0] for key in ("lo", "hi"))
        shared = runner.committed.shared

        def combined(path):
            static = policy.pose_values(field, path) - shared.GEOMETRY_PADDING
            actor = policy.motion_tracker.paired_rectangle_clearance(
                field, path, (lower + upper) / 2, (upper - lower) / 2) - shared.PADDING
            return np.minimum(static, actor)

        bound = combined(predicted)
        assert abs(float(bound.min()) - minimum) <= 1e-10
        reserve = bound - .15 - position - heading
        worst = int(np.argmin(reserve[1:])) + 1
        negative = np.flatnonzero(reserve[1:] < 0.) + 1
        actual = combined(pose)
        truth = runner.exact.actor_at(setup["actor"], trace["time"][departure - 1:])
        gap = float(max(0., np.maximum(lower - truth, truth - upper).max()))
        assert gap <= 1e-7
        return {"native_departure": departure, "worst_native": departure + worst,
                "first_negative_native": departure + int(negative[0]) if len(negative) else None,
                "minimum_reserve_m": float(reserve[worst]), "bound_at_worst_m": float(bound[worst]),
                "position_error_at_worst_m": float(position[worst]), "heading_error_at_worst_rad": float(angle[worst]),
                "heading_margin_at_worst_m": float(heading[worst]),
                "maximum_position_error_m": float(position.max()), "maximum_heading_error_rad": float(angle.max()),
                "tightest_diagnostic_clearance_on_measured_poses_m": float(actual[1:].min()),
                "measured_minimum_clearance_m": float(trace["clearance"][departure:].min()),
                "actor_coverage_gap_m": gap, "brake_replay_steps": physical.STOP}

    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        rows = {arm: characterize(arm) for arm in TRIALS}
        assert abs(rows["west-rpp"]["minimum_reserve_m"] - (-.19772763385176975)) <= 1e-10
        assert rows["west-dwa"]["minimum_reserve_m"] >= 0.
        result = OUT / "drive/RESULT.json"
        result.parent.mkdir()
        driver.pilot.write(result, {"passed": True, "arms": rows, "new_physical_steps": 0,
                                    "original_west_rpp_classification": "technical_censor"})


if __name__ == "__main__":
    main()
