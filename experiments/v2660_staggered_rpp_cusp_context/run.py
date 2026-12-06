"""Recreate the RPP gear flip while varying only the supplied plan endpoint."""
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import EXP, HERE, OUT, REFERENCE, ROOT, load


def scoped(folder, file, name):
    original = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(folder / "dispatch.py")
        return load(folder / file, name)
    finally:
        sys.modules["dispatch"] = original


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for file, sha in manifest.items():
            assert hashlib.sha256((ROOT / file).read_bytes()).hexdigest() == sha, file
        runner = scoped(EXP / "v2637_staggered_signed_reference_physical", "run.py", "v2660_static_reference")
        qualifier = scoped(EXP / "v2644_staggered_signed_native_entry", "run.py", "v2660_frozen_rpp")
        native = scoped(EXP / "v2469_dynamic_native_proposal_binding", "run.py", "v2660_view")
        driver, dense, fixed, _ = runner.committed.reference.modules()
        sys.path.insert(0, str(driver.OLD))
        import policy

        task = runner.read(runner.NATIVE / "staggered_partition/TASK.json")
        setup = runner.read(REFERENCE / "vehicle/SETUP.json")
        public = runner.worker.public_setup(setup)
        vehicle, _, _, _, commands, _ = runner.worker.prefix.recorded_vehicle(REFERENCE / "vehicle", setup, dense)
        previous = [json.loads(line) for line in (REFERENCE / "NATIVE_DECISIONS.jsonl").read_text().splitlines()][-1]
        tick = previous["native"]
        assert tick == 4050 and previous["reply"]["command"][0] > 0.
        for row in commands[:tick]:
            vehicle.step(row[1], row[2], row[5])
        packet = vehicle.scan()
        assert vehicle.count == tick and vehicle.maximum_ctrl_error == 0.
        full = np.asarray(task["signed_path"])
        reverse = int(np.flatnonzero(full[:, 3] == -1)[0]) - 1
        end = reverse + int(np.flatnonzero(full[reverse + 1:, 3] == 1)[0])
        history = [json.loads(line) for line in (REFERENCE / "SIGNED_BLOCKS.jsonl").read_text().splitlines()]
        index = [row["route_cursor"] for row in history if row["kind"] == "native_motion"][-1]
        x, y, yaw = vehicle.body()[:3]
        rear = np.array([x - .3 * math.cos(yaw), y - .3 * math.sin(yaw)])
        window = full[index:min(index + 21, end + 1), :2]
        cursor = min(index + int(np.argmin(np.linalg.norm(window - rear, axis=1))), end - 1)
        leg = full[cursor:end + 1, :3].tolist()
        original_path = full[cursor:, :3].tolist()
        scan = {name: packet[name] for name in ("native_tick", "time", "xy", "yaw", "ranges")}
        measured = {"body": list(vehicle.body()), "scan": scan, "path": original_path, "leg": leg}
        assert previous["input_sha256"] == hashlib.sha256(
            json.dumps(measured, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

        output = OUT / "drive"
        output.mkdir()
        view = native.ControllerView(vehicle, packet, REFERENCE / "vehicle")
        field = policy.Gate(public).footprint
        measured_root = fixed.live_origin(vehicle, packet["time"])
        initial = fixed.rpccr_pose.initial(measured_root)
        initial["state"][4] = measured_root["lateral_m_s"]
        comparisons = {}
        for name, path in (("original", original_path), ("reverse_leg_only", leg)):
            reply = qualifier.rpp(driver, view, {**task, "path": path, "leg": leg}, manifest, output)
            assert reply["costmap_sha256"] == previous["reply"]["costmap_sha256"]
            pair = reply.get("command")
            row = {"reply": reply, "candidate_path_points": len(path), "certificates": []}
            if pair and -.1 <= pair[0] <= -.005 and abs(pair[1]) <= abs(pair[0]) / 1.32 + 1e-12:
                for length in (320, 160, 80, 40, 20, 5):
                    model = runner.committed.control.predictor(fixed, runner.worker.exact, public, initial)
                    requests = np.vstack((np.broadcast_to(pair, (length, 2)), np.zeros((2200, 2))))
                    proof, poses = runner.certify(model, requests, -1, field, policy, public)
                    end_x, end_y, end_yaw = poses[-1]
                    end_rear = (end_x - .3 * math.cos(end_yaw), end_y - .3 * math.sin(end_yaw))
                    row["certificates"].append({"duration": length, "proof": proof,
                        "stopped_distance_to_cusp_m": math.dist(end_rear, full[end, :2]),
                        "stopped_heading_error_rad": abs(math.remainder(end_yaw - full[end, 2], math.tau))})
            comparisons[name] = row
        base.record.save(output / "RESULT.json", base.record.transport.encoded({
            "completed": True, "root_native": tick, "cursor": cursor,
            "current_distance_to_cusp_m": math.dist(rear, full[end, :2]), "observed_original": previous,
            "original_return_reproduced": comparisons["original"]["reply"]["command"] == previous["reply"]["command"],
            "comparisons": comparisons, "new_physical_steps": 0, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
