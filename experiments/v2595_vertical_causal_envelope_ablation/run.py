"""Change only the causal actor envelope at both measured long-arm handoffs."""
import gzip
import hashlib
import json
import os
import sys

import numpy as np

from dispatch import EPISODES, EXP, OUT, ROOT, STATIC, STOP, load


def check_episode(episode, committed, base, dense, fixed, exact, periodic, saved, policy):
    scope, departure, controls_scope = episode
    folder = scope / "vehicle"
    setup, commands = (base.read(folder / name) for name in ("SETUP.json", "BODY_COMMANDS.json"))
    public = {key: setup[key] for key in ("known", "actuator_ids", "limits", "slew_per_second", "dt")}
    prod, field = fixed.ProductionGate(public), policy.Gate(public).footprint
    with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as data, np.load(
        folder / "INITIAL_STATE.npz", allow_pickle=False,
    ) as initial:
        trace = {name: data[name] for name in ("qpos", "qvel", "ctrl", "time")}
        state = initial["state"]
    with np.load(controls_scope / f"{departure}_modeled_reference_MODELED_PLAN.npz", allow_pickle=False) as plan:
        requests, remembered_lower, remembered_upper = (
            plan[name] for name in ("requests", "actor_lower", "actor_upper"))
    assert len(commands) == len(trace["time"]) and len(requests) > 6800 + STOP
    assert departure % 5 == 0 and packets[departure // 5]["native_tick"] == departure
    epoch = packets[departure // 5]["time"]
    actual_result = base.read(scope / "RESULT.json")
    assert actual_result["classification"] == "strict_arrival" and actual_result["matched_late_prefix_native"] == departure
    previous = [json.loads(row) for row in (scope / "SEGMENTS.jsonl").read_text().splitlines()]
    old_blocks = [row for row in previous if row.get("kind") == "BLOCK"]
    old_zero = {row["relative_native"]: row["proof"] for row in previous if row.get("kind") == "ZERO"}
    assert [(row["relative_start"], row["relative_end"]) for row in old_blocks] == [
        (0, 3400), (3400, 6800), (6800, len(requests) - STOP)]

    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    history_packets = packets[:departure // 5 + 1]
    first, history, fault = committed.control.geometry_screen.phase_history(actor, history_packets)
    assert first is not None and fault is None
    ages = np.arange(len(requests) + 1) * committed.shared.DT
    envelopes = committed.shared.hull(actor, history, epoch, ages, periodic, policy.union_belief)
    lo, hi = envelopes["periodic_history"]
    assert np.array_equal(lo, remembered_lower) and np.array_equal(hi, remembered_upper)
    vehicle = saved.SavedVehicle(trace, state, packets, commands, public)
    vehicle.adapter = exact.exact_adapter(dense.ref, public)
    results = []
    for archived in old_blocks:
        begin, end = (archived[name] for name in ("relative_start", "relative_end"))
        actual = departure + begin
        for line in commands[vehicle.count:actual]:
            vehicle.step(line[1], line[2], line[5])
        assert vehicle.count == actual
        root = fixed.live_origin(vehicle, epoch + begin * committed.shared.DT)
        scheduled = np.vstack((requests[begin:end], np.zeros((STOP, 2))))
        assert all(np.array_equal(row, request[1:3]) for row, request in zip(
            scheduled[:end - begin], commands[actual:departure + end], strict=True))
        row = {"actual_native": actual, "relative_begin": begin, "relative_end": end, "envelopes": {}}
        for name, envelope in envelopes.items():
            if envelope is None:
                row["envelopes"][name] = {"available": False}
                continue
            lower, upper = envelope
            hold, _ = committed.zero_proof(prod, policy, field, root,
                (lower[begin:begin + STOP + 1], upper[begin:begin + STOP + 1]))
            block, _, _ = committed.sequence_proof(fixed, exact, public, policy, field, root,
                (lower[begin:end + STOP + 1], upper[begin:end + STOP + 1]), scheduled)
            if name == "periodic_history":
                assert hold == old_zero[begin] and block == archived["proof"], (scope, begin)
            row["envelopes"][name] = {"available": True, "standalone_brake": hold,
                                     "motion_and_brake": block, "admitted": hold["admitted"] and block["admitted"]}
        results.append(row)

    # Read evaluator truth only after all causal certificates have been constructed.
    truth = exact.actor_at(setup["actor"], epoch + ages)
    for row in results:
        begin, limit = row["relative_begin"], row["relative_end"] + STOP + 1
        for name, envelope in envelopes.items():
            if envelope is None:
                continue
            lower, upper = envelope
            gap = float(max(0., np.maximum(lower[begin:limit] - truth[begin:limit],
                                            truth[begin:limit] - upper[begin:limit]).max()))
            entry = row["envelopes"][name]
            entry["actor_coverage_gap_m"] = gap
            entry["admitted_and_covered"] = entry["admitted"] and gap <= 1e-7
    return {"departure_native": departure, "causal_first_track_native": first,
            "actuator_reconstruction_error": vehicle.maximum_ctrl_error, "blocks": results}


def main():
    assert sys.argv[1:] == ["envelope-ablation", "screen"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    committed = load(EXP / "v2567_vertical_east_committed_suffix/run.py", "same_route_envelope_ablation")
    dense = load(EXP / "v2390_dense_causal_prospective/run.py")
    fixed = load(EXP / "v2326_global_static_bound_allocator/run_fixed.py")
    fixed.OUT = STATIC
    saved = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    periodic = load(EXP / "v2361_crossing_periodic_constraint_tube/tube.py")
    import policy

    with base.locks():
        for file, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / file).read_bytes()).hexdigest() == sha, file
        phases = {key: check_episode(episode, committed, base, dense, fixed, exact, periodic, saved, policy)
                  for key, episode in EPISODES.items()}
        result = OUT / "drive/RESULT.json"
        result.parent.mkdir()
        result.write_text(json.dumps({"passed": True, "phases": phases, "new_physical_steps": 0,
                                      "new_formal_outcomes": 0}, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
