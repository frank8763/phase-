"""Read the first causal decisions and terminal outcomes in all four cells."""
from datetime import datetime, timezone
import gzip
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2455_a_causal_phase_seed_final_readout"
PARENT = RUNS / "v2454_a_causal_phase_seed_last_cell"
ORIGINAL = RUNS / "v2452_a_causal_phase_seed_cross"
ANCHOR = RUNS / "v2450_a_bounded_causal_timing_transfer"
PARENT_WAVE = "phase-v2454-a-causal-phase-seed-last-cell"
ORIGINAL_WAVE = "phase-v2452-a-causal-phase-seed-cross"
ANCHOR_WAVE = "phase-v2450-a-bounded-causal-timing-transfer"
WAVE = "phase-v2455-a-causal-phase-seed-final-readout"
PAPER = ROOT / "docs/PHASE_A_CROSSED_PHASE_AND_SEED_20261206.md"
CELLS = ((1, 10060106, "p1-s06"), (2, 10060106, "p2-s06"),
         (1, 10060107, "p1-s07"), (2, 10060107, "p2-s07"))
ARMS = ("stationary", "active")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def audit_measurement(base, binder, indexer, root, receipt, token):
    drive = root / "visible_crossing_A/REFERENCE/drive"
    path = drive / "RESULT.json"
    binder.bound_git(base, path, receipt)
    result = base.read(path)
    assert result["new_physical_steps"] == 0 and result["acquired_actual_native_zero_packet"]
    index = indexer.indexed_members(base, receipt, token)
    hashes = {}
    for name in ("INITIAL_STATE.npz", "SENSORS.json.gz", "SETUP.json", "scene_model.mjb"):
        file = drive / "vehicle" / name
        relative = str(file.relative_to(ROOT))
        hashes[name] = index[relative]
        assert binder.digest(base.record, file) == hashes[name]
    assert hashes["scene_model.mjb"] == result["model_sha256"]
    with gzip.open(drive / "vehicle/SENSORS.json.gz", "rt") as stream:
        packet, = json.load(stream)
    assert packet["native_tick"] == 0
    return {"reset_sha256": hashes["INITIAL_STATE.npz"], "model_sha256": result["model_sha256"],
            "first_packet_sha256": result["actual_reference_first_packet_sha256"]}, packet, path


def report_table(stream, cells):
    print("| Phase advance (s) | Sensing seed | Observation arm | Actor bound at 37.5 s (m) | "
          "Actor bound at 40 s (m) | Measured outcome | Actual steps | Terminal distance (m) |",
          "| ---: | ---: | --- | ---: | ---: | --- | ---: | ---: |", sep="\n", file=stream)
    for row in cells:
        for arm, item in row["arms"].items():
            by_tick = {event["native"]: event["actor_m"] for event in item["decisions"]}
            fmt = lambda value: "—" if value is None else f"{value:.6f}"
            print(f"| {row['phase_s']} | {row['seed']} | {arm} | {fmt(by_tick.get(3750))} | "
                  f"{fmt(by_tick.get(4000))} | {item['classification'].replace('_',' ')} | "
                  f"{item.get('physical_native', '—')} | {fmt(item.get('terminal_distance_m'))} |", file=stream)


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+2800
    while not (PARENT / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", PARENT_WAVE]).returncode == 0
        time.sleep(10)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Phase controlled A1 phase and sensing-seed cross with fixed timing."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    sources = [HERE / "report.py", once]

    def bind(path, tag):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        sources.extend((path, receipt))
        return base.read(path)

    new = bind(PARENT / "ASSIGNMENTS.json", PARENT_WAVE+"-summary")
    anchor = bind(ANCHOR / "ASSIGNMENTS.json", ANCHOR_WAVE+"-summary")
    registered = bind(ORIGINAL / "REGISTERED_CELLS.json", ORIGINAL_WAVE+"-p2-s06-measurement")
    bind(PARENT / "ASSIGNMENTS.json", PARENT_WAVE+"-summary")
    error = PARENT / "ORIGINAL_LEDGER_FAILURE.console"
    receipt = helper.receipt(PARENT_WAVE+"-summary")
    binder.bound_git(base, error, receipt)
    sources.extend((error, receipt))
    assert "FileExistsError" in error.read_text()
    assert list(new) == sorted(registered["new_cells"])
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    cells, packets = [], {}
    for phase, seed, label in CELLS:
        anchored = label == "p1-s06"
        transferred = label == "p2-s07"
        folder = ANCHOR if anchored else (PARENT if transferred else ORIGINAL) / label
        tag = ANCHOR_WAVE if anchored else f"{PARENT_WAVE if transferred else ORIGINAL_WAVE}-{label}"
        state = anchor if anchored else new[label]
        measurement = helper.receipt(tag+"-measurement")
        measured = None
        measurement_path = folder / "visible_crossing_A/REFERENCE/drive/RESULT.json"
        if measurement_path.is_file():
            measured, packet, path = audit_measurement(base, binder, indexer, folder, measurement, token)
            packets[label] = packet
            sources.extend((measurement, path))
        else:
            assert all(outcome["classification"] == "unexecuted" for outcome in state.values())
            if measurement.is_file():
                sources.append(measurement)
        result = {"label": label, "phase_s": phase, "seed": seed, "measurement": measured, "arms": {}}
        for arm in ARMS:
            outcome = state[arm]
            row = {**outcome, "decisions": []}
            result["arms"][arm] = row
            if outcome["classification"] in ("technical_censor", "unexecuted"):
                continue
            drive = folder / arm / "visible_crossing_A/NAVIGATE/drive"
            physical = f"{tag}-{arm}-physical"
            terminal = bind(drive / "RESULT.json", physical)
            assert terminal["stop_native"] == 2200 and terminal["full_stop_complete"]
            for evidence in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT", "PAIR_ENTRY_AUDIT"):
                assert bind(drive / f"{evidence}.json", physical)["passed"]
            log = drive / "ACTIVE_OBSERVATION.jsonl"
            receipt = helper.receipt(physical)
            binder.bound_git(base, log, receipt)
            sources.extend((log, receipt))
            events = [json.loads(line) for line in log.read_text().splitlines()]
            row["decisions"] = [{"native": event["native"], "admitted": event["used"],
                "actor_m": event["certificate"]["actor_m"] if event["certificate"] else None}
                for event in events if event["action"] == "FINISH"]
            assert [event["native"] for event in row["decisions"]] in ([], [3750], [3750, 4000])
        cells.append(result)
    models = {row["measurement"]["model_sha256"] for row in cells if row["measurement"] is not None}
    assert len(models) == 1
    pairs = {}
    for phase in (1, 2):
        left, right = [cell for cell in cells if cell["phase_s"] == phase]
        if left["label"] not in packets or right["label"] not in packets:
            continue
        x, y = (packets[cell["label"]] for cell in (left, right))
        pairs[phase] = {
            "same_reset_archive_bytes": left["measurement"]["reset_sha256"] == right["measurement"]["reset_sha256"],
            "same_clean_ranges": x["raw_lidar"] == y["raw_lidar"],
            "different_noisy_rays": sum(a != b for a, b in zip(x["ranges"], y["ranges"], strict=True)),
        }
    early = {}
    for cell in cells:
        for arm, row in cell["arms"].items():
            bound = next((item["actor_m"] for item in row["decisions"] if item["native"] == 3750), None)
            if bound is not None:
                early[cell["phase_s"], cell["seed"], arm] = bound
    contrasts = {}
    for arm in ARMS:
        known = {(phase, seed): value for (phase, seed, label), value in early.items() if label == arm}
        contrasts[arm] = {"phase_shift_at_seed_m": {
            str(seed): known[2, seed]-known[1, seed] for seed in (10060106, 10060107)
            if (1, seed) in known and (2, seed) in known},
            "seed_change_at_phase_m": {str(phase): known[phase, 10060107]-known[phase, 10060106]
            for phase in (1, 2) if (phase, 10060106) in known and (phase, 10060107) in known}}
    with PAPER.open("x") as stream:
        print("# Phase and sensing seed crossed at a fixed A1 decision rule\n", file=stream)
        print("The original route and compiled model are shared. Both observation arms in each cell "
              "use the same initial state, first packet, action sizes and two checkpoint rule. "
              "The first cell comes from the earlier V2450 test, and the other three were "
              "registered together before measurements. Each admitted physical trial includes "
              "complete 2,200-step braking, exact full-state replay and independent audits.\n", file=stream)
        report_table(stream, cells)
        print("\nThe original dispatcher hit an exclusive-create ledger error after the first "
              "two new cells. Their audited physical archives were already complete. "
              "The never-acquired third cell was executed once under a separate bounded "
              "scope without changing its frozen task bytes. The original failed ledger and "
              "the third cell's original unexecuted status remain in the record.", file=stream)
        print("\nA dash marks a checkpoint without a measured causal decision. "
              "The common prediction threshold was 0.243534 m. Within a fixed phase, seed "
              "changes are compared on actual measurements; these four development conditions "
              "support case-wise interpretation and no population estimate. Formal counts are unchanged.\n", file=stream)
        for phase, row in pairs.items():
            reset = "matched" if row["same_reset_archive_bytes"] else "differed"
            clean = "matched" if row["same_clean_ranges"] else "differed"
            print(f"At +{phase} s the full reset archive bytes {reset}, the clean first-packet "
                  f"rays {clean}, and {row['different_noisy_rays']} noisy first-packet rays differed.", file=stream)
        print("\nThe following differences concern the common 37.5 s checkpoint.\n", file=stream)
        print("| Observation arm | +2 s minus +1 s, seed 10060106 (m) | +2 s minus +1 s, seed 10060107 (m) | "
              "Seed 10060107 minus 10060106, +1 s (m) | Seed 10060107 minus 10060106, +2 s (m) |",
              "| --- | ---: | ---: | ---: | ---: |", sep="\n", file=stream)
        for arm, row in contrasts.items():
            phase, seed = row["phase_shift_at_seed_m"], row["seed_change_at_phase_m"]
            values = [phase.get("10060106"), phase.get("10060107"), seed.get("1"), seed.get("2")]
            rendered = " | ".join("—" if v is None else f"{v:+.6f}" for v in values)
            print(f"| {arm} | {rendered} |", file=stream)
    record.save(OUT / "drive/RESULT.json", record.transport.encoded({
        "cells": cells, "within_phase_seed_reset_checks": pairs, "new_physical_steps": 0, "new_formal_tasks": 0,
        "early_bound_contrasts": contrasts,
    }))
    helper.publish(base, "summary", OUT, [*sources, PAPER])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
