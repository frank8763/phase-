"""Reconstruct the measured west brake nodes with the original predictor."""
import gzip
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import BOUND, EXP, FLOOR, OUT, PARTITION, ROOT, STATIC, STOP, TICKS, WIDER, load


def main():
    assert sys.argv[1:] == ["west-measured", "screen"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    committed = load(EXP / "v2567_vertical_east_committed_suffix/run.py", "west_measured_brake_functions")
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
        public = {name: setup[name] for name in ("known", "actuator_ids", "limits", "slew_per_second", "dt")}
        prod, field = fixed.ProductionGate(public), policy.Gate(public).footprint
        with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
            packets = json.load(stream)
        with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as data, np.load(
            folder / "INITIAL_STATE.npz", allow_pickle=False,
        ) as zero:
            trace = {key: data[key] for key in ("qpos", "qvel", "ctrl", "time")}
            initial = zero["state"]
        model_path = PARTITION / f"drive/{BOUND}_modeled_reference_MODELED_PLAN.npz"
        with np.load(model_path, allow_pickle=False) as model:
            states, lo, hi = (model[key] for key in ("states", "actor_lower", "actor_upper"))
        modeled_nodes = {row["native"]: row for row in base.read(
            PARTITION / f"drive/{BOUND}_modeled_reference_BRAKE_NODES.json")}
        vehicle = saved.SavedVehicle(trace, initial, packets, commands, public)
        vehicle.adapter = exact.exact_adapter(dense.ref, public)
        epoch = packets[BOUND // 5]["time"]
        rows = []
        for relative in TICKS:
            native = BOUND + relative
            for command in commands[vehicle.count:native]:
                vehicle.step(command[1], command[2], command[5])
            stamp = epoch + relative * committed.shared.DT
            assert abs(packets[native // 5]["time"] - stamp) <= 1e-8
            origin = fixed.live_origin(vehicle, stamp)
            bounds = lo[relative:relative + STOP + 1], hi[relative:relative + STOP + 1]
            assert len(bounds[0]) == len(bounds[1]) == STOP + 1
            code, metrics, record, start = prod.trace(origin, 0., 0., capture=True)
            assert code == 0 and np.isfinite(record).all()
            poses = np.vstack((start["state"][:3], record[:STOP, :3]))
            output, _ = committed.certificate(policy, field, poses, bounds, native, bool(metrics[2]),
                                             float(min(metrics[:2]) - committed.shared.GEOMETRY_PADDING))
            end = record[STOP-50:STOP]
            settled = bool(np.linalg.norm(end[:, 3:5], axis=1).max() <= .03 and abs(end[:, [5, 7]]).max() <= .03)
            modeled = modeled_nodes[relative]
            actor = exact.actor_at(setup["actor"], stamp + public["dt"] * np.arange(STOP + 1))
            coverage = float(max(0., np.maximum(bounds[0] - actor, actor - bounds[1]).max()))
            rows.append({"relative_native": relative, "actual_native": native,
                         "modeled_zero_brake": modeled, "actual_zero_brake": output, "settled_predicted_tail": settled,
                         "actual_minus_modeled_xy_m": (np.asarray(start["state"][:2]) - states[relative, :2]).tolist(),
                         "yaw_error_rad": math.remainder(start["state"][2] - states[relative, 2], math.tau),
                         "actual_native_speed_m_s": float(origin["body"][3]), "actor_coverage_gap_m": coverage,
                         "eligible_for_followup": bool(output["admitted"] and settled and coverage <= 1e-7)})
        prior = [json.loads(line) for line in (drive / "SEGMENTS.jsonl").read_text().splitlines()]
        observed, = [row["proof"] for row in prior if row.get("kind") == "ZERO" and row["relative_native"] == TICKS[-1]]
        assert observed == rows[-1]["actual_zero_brake"] and not observed["admitted"]
        output = OUT / "drive/RESULT.json"
        output.parent.mkdir()
        output.write_text(json.dumps({"passed": True, "threshold_m": FLOOR, "roots": rows,
                                      "original_refusal_exact": True, "new_physical_steps": 0,
                                      "new_formal_outcomes": 0}, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
