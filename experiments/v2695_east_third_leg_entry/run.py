"""Check the first forward proposal from the audited measured cusp."""
import hashlib
import math
import os
import sys

import numpy as np

from dispatch import DRIVE, EXP, OUT, PARENT, ROOT, load


def main():
    assert sys.argv[1:] == ["third", "saved"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, sha in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        folder = EXP / PARENT.name
        sys.modules["dispatch"] = load(folder / "dispatch.py", "phase_v2695_static_inputs")
        original = load(folder / "static_policy.py", "phase_v2695_static_source")
        common = original.common
        runner = common.frozen_reference("run.py", "phase_v2695_reference_policy")
        modules = runner.committed.reference.modules()
        driver, dense, fixed, _ = modules
        sys.path.insert(0, str(driver.OLD))
        import policy

        tape = DRIVE / "vehicle"
        setup = base.read(tape / "SETUP.json")
        vehicle, _, _, _, commands, _ = runner.worker.prefix.recorded_vehicle(tape, setup, dense)
        for row in commands:
            vehicle.step(row[1], row[2], row[5])
        assert vehicle.count == len(commands) == 10320 and common.stopped(vehicle) and vehicle.maximum_ctrl_error <= 1e-8
        packet = vehicle.scan()
        task = base.read(common.QUALIFICATION / common.KEY / "TASK.json")
        legs = common.route_legs(task)
        previous_goal, previous_yaw = common.target_for(task, legs[1][2], False)
        assert common.at_target(vehicle.body(), previous_goal, previous_yaw, .10, .15)
        gear, start, path = legs[2]
        assert gear == 1
        goal, yaw = common.target_for(task, path, False)
        active = path.tolist()
        route = {**task, "path": active, "leg": active, "cursor": start, "goal_xy": goal, "goal_yaw": yaw}
        public = runner.worker.public_setup(setup)
        query = common.live_query(driver, fixed, "RP-CCR", public, manifest, OUT / "SOLVER")
        reply = query(vehicle, packet, route)
        origin = fixed.live_origin(vehicle, packet["time"])
        initial = fixed.rpccr_pose.initial(origin)
        initial["state"][4] = origin["lateral_m_s"]
        field = policy.Gate(public).footprint
        results = []
        prefix = common.proposal_commands("RP-CCR", reply, gear, common.DURATIONS[0])

        def certificate(wanted):
            predictor = runner.committed.control.predictor(fixed, runner.worker.exact, public, initial)
            return runner.certify(predictor, np.vstack((wanted, np.zeros((2200, 2)))), gear, field, policy, public)

        hold, _ = certificate(np.empty((0, 2)))
        if hold["admitted"] and prefix is not None:
            for duration in common.DURATIONS:
                if duration > len(prefix):
                    continue
                proof, poses = certificate(prefix[:duration])
                progress = math.dist(vehicle.body()[:2], goal) - math.dist(poses[-1, :2], goal)
                eligible = bool(proof["admitted"] and (progress >= .005 or common.at_target(poses[-1], goal, yaw, .07, .12)))
                results.append({"duration": duration, "proof": proof, "progress_m": progress, "eligible": eligible})
        selected = next((row for row in results if row["eligible"]), None)
        output = OUT / "drive"
        output.mkdir()
        base.record.save(output / "RESULT.json", base.record.transport.encoded({"completed": True, "native_tick": vehicle.count,
            "route_index": start, "hold": hold, "reply": reply, "certificates": results, "selected": selected,
            "new_physical_steps": 0, "solver_calls": 1, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
