"""Screen the original full brake from the measured fourth-leg entry."""
import hashlib
from itertools import product
import os
import sys

import numpy as np

from dispatch import DRIVE, EXP, OUT, PARENT, PRIOR, ROOT, load


def main():
    assert sys.argv[1:] == ["fourth", "saved"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        home = EXP / PARENT.name
        sys.modules["dispatch"] = load(home / "dispatch.py", "phase_v2693_physical_inputs")
        original = load(home / "static_policy.py", "phase_v2693_physical_policy")
        runner = original.frozen_reference("run.py", "phase_v2693_reference")
        driver, dense, fixed, _ = runner.committed.reference.modules()
        sys.path.insert(0, str(driver.OLD))
        import policy

        common = original.common
        folder = DRIVE / "vehicle"
        setup = base.read(folder / "SETUP.json")
        assert setup["actor"] is None
        vehicle, _, _, packet_rows, commands, _ = runner.worker.prefix.recorded_vehicle(folder, setup, dense)
        for row in commands:
            vehicle.step(row[1], row[2], row[5])
        assert vehicle.count == len(commands) == 17720 and common.stopped(vehicle) and vehicle.maximum_ctrl_error <= 1e-8
        packet = packet_rows[-1]
        assert packet["native_tick"] == vehicle.count
        task = base.read(common.QUALIFICATION / common.KEY / "TASK.json")
        legs = common.route_legs(task)
        before_goal, before_yaw = common.target_for(task, legs[2][2], False)
        gear, _, route = legs[3]
        assert gear == -1
        goal, yaw = common.target_for(task, route, False)
        audited = base.read(DRIVE / "RESULT.json")
        distance, heading = runner.pose(vehicle, before_goal, before_yaw)
        assert common.at_target(vehicle.body(), before_goal, before_yaw, .10, .15)
        assert distance == audited["third_leg_terminal_distance_m"] and heading == audited["third_leg_heading_error_rad"]

        origin = fixed.live_origin(vehicle, packet["time"])
        initial = fixed.rpccr_pose.initial(origin)
        initial["state"][4] = origin["lateral_m_s"]
        public = runner.worker.public_setup(setup)
        field = policy.Gate(public).footprint
        brake = np.zeros((2200, 2))

        def certify(wanted):
            predictor = runner.committed.control.predictor(fixed, runner.worker.exact, public, initial)
            return runner.certify(predictor, wanted, gear, field, policy, public)

        hold, _ = certify(brake)
        results = []
        if hold["admitted"]:
            for speed, curvature, duration in product((-.03, -.04), (-1., -.5, 0., .5, 1.), (80, 160, 320, 400, 480, 640, 800)):
                command = (speed, curvature * abs(speed) / 1.32)
                wanted = np.vstack((np.broadcast_to(command, (duration, 2)), brake))
                proof, poses = certify(wanted)
                position_error = float(np.linalg.norm(poses[-1, :2] - goal))
                angle_error = abs(float(np.arctan2(np.sin(poses[-1, 2] - yaw), np.cos(poses[-1, 2] - yaw))))
                results.append({"command": command, "duration": duration, "proof": proof, "distance_m": position_error,
                                "heading_error_rad": angle_error, "qualified": bool(proof["admitted"] and
                                    common.at_target(poses[-1], goal, yaw, .07, .12))})
        output = OUT / "drive"
        output.mkdir()
        selection = min((row for row in results if row["qualified"]), default=None,
                        key=lambda row: (row["duration"], row["distance_m"], row["heading_error_rad"]))
        base.record.save(output / "RESULT.json", base.record.transport.encoded({"completed": True, "native_tick": vehicle.count,
            "hold": hold, "attempted": len(results), "bank_size": 70, "results": results, "selected": selection,
            "new_physical_steps": 0, "new_solver_calls": 0, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
