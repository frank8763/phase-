"""Compare the original four stacks under the same admission and observation."""
import hashlib
import sys
import os

import numpy as np

from dispatch import DRIVE, EXP, OUT, PARENT, ROOT, RPCCR, load


def main():
    assert sys.argv[1:] == ["third", "saved"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, sha in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        source = EXP / PARENT.name
        sys.modules["dispatch"] = load(source / "dispatch.py", "phase_v2697_original_inputs")
        original = load(source / "static_policy.py", "phase_v2697_original_policy")
        common = original.common
        runner = common.frozen_reference("run.py", "phase_v2697_reference")
        modules = runner.committed.reference.modules()
        driver, dense, fixed, _ = modules
        sys.path.insert(0, str(driver.OLD))
        import policy

        folder = DRIVE / "vehicle"
        setup = base.read(folder / "SETUP.json")
        vehicle, _, _, _, commands, _ = runner.worker.prefix.recorded_vehicle(folder, setup, dense)
        for row in commands:
            vehicle.step(row[1], row[2], row[5])
        assert vehicle.count == 10320 and common.stopped(vehicle) and vehicle.maximum_ctrl_error <= 1e-8
        packet = vehicle.scan()
        task = base.read(common.QUALIFICATION / common.KEY / "TASK.json")
        gear, start, path = common.route_legs(task)[2]
        assert gear == 1
        goal, yaw = common.target_for(task, path, False)
        route = {**task, "path": path.tolist(), "leg": path.tolist(), "goal_xy": goal, "goal_yaw": yaw, "cursor": start}
        public = runner.worker.public_setup(setup)
        field = policy.Gate(public).footprint
        origin = fixed.live_origin(vehicle, packet["time"])
        initial = fixed.rpccr_pose.initial(origin)
        initial["state"][4] = origin["lateral_m_s"]
        brake = np.zeros((2200, 2))

        def check(commands, direction):
            predictor = runner.committed.control.predictor(fixed, runner.worker.exact, public, initial)
            proof, poses = runner.certify(predictor, np.vstack((commands, brake)), direction, field, policy, public)
            return vehicle.count, poses, proof

        archived = base.read(RPCCR / "drive/RESULT.json")
        assert check(np.empty((0, 2)), gear)[2] == archived["hold"] and archived["hold"]["admitted"]
        tallies = {}
        for method in ("RP-CCR", "RPP", "DWA", "MPPI"):
            records, replies = [], []
            if method != "RP-CCR":
                live = common.live_query(driver, fixed, method, public, manifest, OUT / "solvers" / method.lower())

            def query(vehicle, packet, route, attempt):
                reply = archived["reply"] if method == "RP-CCR" else live(vehicle, packet, route)
                replies.append({"attempt": attempt, "reply": reply})
                return reply

            def near(pose):
                return common.at_target(pose, goal, yaw, .07, .12)

            selected, disposition, reason = common.select(method, query, vehicle, packet, route, gear, common.DURATIONS[0],
                                                          check, near, records.append)
            eligible = None
            if selected is not None:
                commands, (_, _, proof), terminal = selected
                eligible = {"duration": len(commands), "proof": proof, "predicted_cusp": terminal, "attempt": replies[-1]["attempt"]}
            if method == "RP-CCR":
                assert eligible["duration"] == archived["selected"]["duration"] and eligible["proof"] == archived["selected"]["proof"]
            tallies[method] = {"selected": eligible, "disposition": disposition, "reason": reason,
                                "replies": replies, "checks": records}
        output = OUT / "drive"
        output.mkdir()
        base.record.save(output / "RESULT.json", base.record.transport.encoded({"completed": True, "native_tick": vehicle.count,
            "shared_observation_sha256": common.observation_hash(packet), "methods": tallies,
            "new_physical_steps": 0, "archived_rpccr_calls": 1, "new_solver_calls": sum(len(tallies[method]["replies"])
                for method in ("RPP", "DWA", "MPPI")), "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
