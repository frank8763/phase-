"""Reconstruct causal actor envelopes on the same true noisy packet prefix."""
import gzip
import hashlib
import json
import os

import numpy as np

from dispatch import EXP, OUT, PRIOR, ROOT, CONDS, load

CHECKPOINTS = (1000, 2000, 2800)


def compare(dense, saved, exact, base, record, phase):
    vehicle_dir = record/"vehicle"
    setup, commands = (base.read(vehicle_dir/name) for name in ("SETUP.json", "BODY_COMMANDS.json"))
    with gzip.open(vehicle_dir/"SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)[:CHECKPOINTS[-1]//5+1]
    assert [p["native_tick"] for p in packets] == list(range(0, CHECKPOINTS[-1]+1, 5))
    with np.load(vehicle_dir/"NATIVE_TRACE.npz", allow_pickle=False) as archive, np.load(
        vehicle_dir/"INITIAL_STATE.npz", allow_pickle=False,
    ) as initial:
        trace = {key: archive[key] for key in ("qpos", "qvel", "ctrl")}
        state = initial["state"]
    from adaptive import TIMES

    public = {key: setup[key] for key in ("known", "actuator_ids", "limits", "slew_per_second", "dt")}
    outcomes = {}
    for name in ("RP-CCR-AXIS", "AXIS-ABLATION"):
        gate = dense.ref.GATES[name](public)
        vehicle = saved.SavedVehicle(trace, state, packets, commands, public)
        vehicle.adapter = exact.exact_adapter(dense.ref, public)
        rows, fault = [], None
        for packet in packets:
            tick = packet["native_tick"]
            if fault is None:
                try:
                    gate.observe({key: packet[key] for key in ("native_tick", "time", "ranges", "xy", "yaw")})
                except (RuntimeError, AssertionError, ValueError) as error:
                    fault = {"native": tick, "reason": f"{type(error).__name__}: {error}"}
            if tick not in CHECKPOINTS:
                continue
            while vehicle.count < tick:
                vehicle.step(0., 0., False)
            outcome = {"native": tick}
            forecast = gate.bundle() if fault is None else None
            if forecast is None:
                outcome["classification"] = "track_unavailable"
            else:
                lo, hi = (np.asarray(forecast[key]) for key in ("lo", "hi"))
                assert lo.shape == hi.shape and lo.shape[0] == len(TIMES) == 2301
                truth = exact.actor_at(setup["actor"], packet["time"]+TIMES)
                excess = np.maximum(lo-truth[:, None], truth[:, None]-hi).max(axis=2).min(axis=1)
                outcome.update(classification="covered" if excess.max()<=1e-7 else "coverage_miss",
                               maximum_excess_m=max(0., float(excess.max())),
                               forecast_miss_native_count=int(np.count_nonzero(excess>1e-7)),
                               cells_at_current_time=len(lo[0]),
                               median_transverse_envelope_width_m=float(np.median(hi[:,:,1].max(axis=1)-lo[:,:,1].min(axis=1))))
                if tick == CHECKPOINTS[-1]:
                    origin = dense.base.current_origin(vehicle)
                    outcome["fixed_prefix_certificates"] = [gate.try_pulse(origin, length, forecast)[0]
                                                            for length in (0, 5, 25, 50, 100)]
            rows.append(outcome)
        outcomes[name] = {"checkpoints": rows, "tracking_fault": fault,
                          "actual_packets": len(packets), "actuator_maximum_error": vehicle.maximum_ctrl_error}
    return {"phase": phase, "forecasters": outcomes}


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    dense = load(EXP/"v2390_dense_causal_prospective/run.py")
    saved = load(EXP/"v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    with base.locks():
        for name, expected in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == expected, name
        status = base.read(PRIOR/"SUMMARY/drive/RESULT.json")["conditions"]
        result = {}
        for phase in CONDS:
            if status[phase]["classification"] == "stationary_observation_complete":
                result[phase] = compare(dense, saved, exact, base, PRIOR/phase/"drive", phase)
            else:
                result[phase] = {"classification": "unexecuted", "source": status[phase]["classification"]}
        (OUT/"drive").mkdir()
        with (OUT/"drive/RESULT.json").open("x") as stream:
            json.dump({"conditions": result, "new_physical_steps": 0, "new_formal_outcomes": 0},
                      stream, indent=2, allow_nan=False)
            stream.write("\n")


if __name__ == "__main__":
    main()
