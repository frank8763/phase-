"""Screen three fixed full-brake extensions from the actual final west state."""
import gzip
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import EXP, FINAL, KEY, OUT, PRIOR, ROOT, STATIC, STOP, WIDER, load


def main():
    assert sys.argv[1:] == ["west-terminal", "screen"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    committed = load(EXP / "v2567_vertical_east_committed_suffix/run.py", "reserved_west_terminal_models")
    dense = load(EXP / "v2390_dense_causal_prospective/run.py")
    fixed = load(EXP / "v2326_global_static_bound_allocator/run_fixed.py")
    fixed.OUT = STATIC
    saved = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    import policy

    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        drive = WIDER / "long/drive"
        folder = drive / "vehicle"
        setup, commands = (base.read(folder / name) for name in ("SETUP.json", "BODY_COMMANDS.json"))
        task = base.read(PRIOR / KEY / "TASK.json")
        public = {name: setup[name] for name in ("known", "actuator_ids", "limits", "slew_per_second", "dt")}
        prod, field = fixed.ProductionGate(public), policy.Gate(public).footprint
        with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
            packets = json.load(stream)
        with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as data, np.load(
            folder / "INITIAL_STATE.npz", allow_pickle=False,
        ) as initial:
            trace = {key: data[key] for key in ("qpos", "qvel", "ctrl", "time")}
            state = initial["state"]
        assert len(commands) == len(trace["time"]) == FINAL
        assert [packet["native_tick"] for packet in packets] == list(range(0, FINAL + 1, 5))
        assert all(cmd[1:3] == [0., 0.] and not cmd[5] for cmd in commands[-STOP:])
        previous = base.read(drive / "RESULT.json")
        actual_distance = math.dist(trace["qpos"][-1, :2], task["goal_xy"])
        assert actual_distance == previous["terminal_distance_m"] > .45
        assert np.linalg.norm(trace["qvel"][-50:, :2], axis=1).max() <= .03
        vehicle = saved.SavedVehicle(trace, state, packets, commands, public)
        vehicle.adapter = exact.exact_adapter(dense.ref, public)
        for request in commands:
            vehicle.step(request[1], request[2], request[5])
        stamp = float(trace["time"][-1])
        root = fixed.live_origin(vehicle, stamp)
        requested = (.06, 0.)
        eq_error, _ = committed.control.first_equivalence(fixed, exact, public, root, prod, requested)

        def public_bounds(length):
            return np.broadcast_to([-5., .8], (length, 2)), np.broadcast_to([5., 1.5], (length, 2))

        brake, _ = committed.zero_proof(prod, policy, field, root, public_bounds(STOP + 1))
        rows = []
        for count in (120, 180, 240):
            requests = np.vstack((np.broadcast_to(requested, (count, 2)), np.zeros((STOP, 2))))
            proof, _, states = committed.sequence_proof(fixed, exact, public, policy, field, root,
                                                        public_bounds(len(requests) + 1), requests)
            final = states[-1]
            distance = math.dist(final[:2], task["goal_xy"])
            heading = abs(math.remainder(final[2] - task["goal_yaw"], math.tau))
            speed = float(np.linalg.norm(final[3:5]))
            rows.append({"moving_native": count, "request": list(requested), "proof": proof,
                         "terminal_distance_m": distance, "terminal_heading_error_rad": heading,
                         "terminal_translation_m_s": speed, "strict_arrival_in_model": distance <= .45 and heading <= .15 and speed <= .03,
                         "causally_admitted": bool(brake["admitted"] and proof["admitted"])})
        # The public box is the sole actor input used by the predictor.
        times = stamp + public["dt"] * np.arange(max(row["moving_native"] for row in rows) + STOP + 1)
        truth = exact.actor_at(setup["actor"], times)
        lo, hi = public_bounds(len(times))
        gap = float(max(0., np.maximum(lo - truth, truth - hi).max()))
        eligible = [row for row in rows if row["causally_admitted"] and row["strict_arrival_in_model"]
                    and row["terminal_distance_m"] <= .42 and gap <= 1e-7]
        result = OUT / "drive/RESULT.json"
        result.parent.mkdir()
        result.write_text(json.dumps({"passed": True, "physical_root_native": FINAL,
            "original_terminal_distance_m": actual_distance, "zero_brake": brake,
            "actor_coverage_gap_m": gap, "first_five_cpp_equivalence_error": eq_error,
            "actuator_reconstruction_error": vehicle.maximum_ctrl_error, "candidates": rows,
            "selected": eligible[0] if eligible else None, "new_physical_steps": 0,
            "new_formal_outcomes": 0}, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
