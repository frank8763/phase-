"""Publish joint geometric qualification and execute its two new references."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / "v2406_joint_crossing_references"
SCREEN = RUNS / "v2405_joint_crossing_screen"
KEY = "visible_crossing_B"
WAVE = "phase-v2406-joint-crossing-references"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait_parent():
    deadline = time.monotonic()+9250
    parent = RUNS / "v2404_joint_readout"
    while not (parent / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2404-joint-readout"]).returncode == 0
        time.sleep(10)
    contender = RUNS / "v2403_vertical_grid_remaining"
    assert (contender / "QUEUE_EXIT").is_file()
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for line in (contender / "OWNED_CHILD").read_text().splitlines():
        unit, pid, ticks, old_boot = line.split()
        path = Path("/proc") / pid / "stat"
        if path.is_file():
            assert boot != old_boot or path.read_text().rsplit(")", 1)[1].split()[19] != ticks, unit


def bind_geometry(base, helper, wrapper):
    geometry = SCREEN / "drive/RESULT.json"
    data = base.read(geometry)
    rows = data["registered_conditions"]
    assert [row["phase_shift_s"] for row in rows] == [4., -4.]
    assert [row["crossing_shift_m"] for row in rows] == [-.30, .30]
    assert (SCREEN / "QUEUE_EXIT").read_text().strip() == "0"
    assert all(row["reference_task"]["seed"] == 10060104 for row in rows)
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    source = [geometry, SCREEN / "QUEUE.once", SCREEN / "OWNED_CHILD", SCREEN / "QUEUE_EXIT"]
    source += [EXP / "v2405_joint_crossing_screen" / name for name in ("PROTOCOL.md", "screen.py")]
    location = RUNS / "v2379_dynamic_crossing_location/drive/RESULT.json"
    location_receipt = helper.receipt("phase-v2381-shifted-crossing-location-screen")
    wrapper.bound_git(base, location, location_receipt)
    assert wrapper.digest(record, location) == data["location_input_sha256"]
    source += [location, location_receipt]
    for row in rows:
        label = row["label"]
        prior = helper.receipt(f"phase-v2381-shifted-crossing-{label}-reference")
        receipt = base.read(prior)
        assert receipt["verified_blocks"] and receipt["verified_members"]
        release = base.transport_api(f"{record.API}/releases/{receipt['release_id']}")
        asset, = (asset for asset in release["assets"] if asset["name"] == "ROUND.INDEX.json")
        raw = record.get_bytes(asset, token)
        assert record.transport.sha(raw) == receipt["index_sha256"]
        index = json.loads(raw)
        assert index["sha256"] == receipt["archive_sha256"]
        members = {entry["name"]: entry["sha256"] for entry in index["members"]}
        for name, sha in row["archived_inputs"].items():
            assert members[name] == wrapper.digest(record, ROOT / name) == sha
        source.append(prior)
    closure = helper.publish(base, "joint-geometry", SCREEN, source)
    wrapper.bound_git(base, geometry, closure)
    return rows, [geometry, closure]


def run_case(base, helper, row, state, source, deadline):
    record = base.record
    if not row["eligible_for_physical_reference"] or time.monotonic()+1000 > deadline:
        return []
    label = row["label"]
    case = OUT / label
    case.mkdir()
    task = case / "TASKS.json"
    record.save(task, record.transport.encoded({"tasks": {KEY: row["reference_task"]}}))
    case_source = [*source, task, OUT / "PREFLIGHT.json"]
    freeze = case / "SOURCE_READBACK.json"
    with base.locks():
        record.sync(case_source, f"Freeze the joint-perturbation physical reference {label}")
        record.save(freeze, record.transport.encoded(record.readback(case_source)))
    state["reference"] = "technical_censor"
    console = helper.invoke(base, label, "reference", 720)
    scope = case / KEY / "REFERENCE"
    actor = scope / "drive/ACTOR_AUDIT.json"
    extras = [*case_source, freeze, console]
    if actor.is_file():
        extras.append(actor)
    receipt = helper.publish(base, f"{label}-reference", scope, extras)
    state["reference"] = helper.qualify_reference(base, scope / "drive")
    if state["reference"] != "arrival":
        return [receipt]
    observation = case / "OBSERVATION"
    (observation / "drive").mkdir(parents=True)
    console = helper.invoke(base, label, "observation", 180)
    check = helper.publish(base, f"{label}-observation", observation, [receipt, freeze, console])
    report = observation / "drive/RESULT.json"
    if report.is_file():
        value = base.read(report)
        state["first_causal_track_native"] = value["first_causal_track_native"]
        short = value["first_checked_common_short_certificate"]
        state["first_short_native"] = short["native_tick"] if short else None
    return [receipt, check]


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_parent()
    deadline = time.monotonic()+2640
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    wrapper = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    wrapper.OUT, wrapper.HERE, wrapper.WAVE = OUT, HERE, WAVE
    wrapper.configure(base, helper)
    record = base.record
    record.transport.api = base.transport_api
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    rows, source = bind_geometry(base, helper, wrapper)
    source += [HERE / name for name in ("PROTOCOL.md", "run.py", "dispatch.py")]
    source += [EXP / name for name in ("v2381_shifted_crossing_references/run.py", "v2299_visible_crossing_reference/run.py",
                                      "v2299_visible_crossing_reference/scene.py", "v2299_visible_crossing_reference/audit.py")]
    anchor = RUNS / "v2368_b_prospective_pair/ANCHORS.json"
    old = helper.receipt("phase-v2368-b-pair-short")
    wrapper.bound_git(base, anchor, old)
    for name, sha in base.read(anchor).items():
        if "/REFERENCE/drive/vehicle/" in name:
            assert wrapper.digest(record, ROOT / name) == sha, name
    source.extend([anchor, old])
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    states = {row["label"]: {"reference": "unexecuted", "first_causal_track_native": None,
                              "first_short_native": None} for row in rows}
    proof = OUT / "SOURCE_READBACK.json"
    with base.locks():
        record.sync(source, "Freeze both registered joint crossing reference conditions")
        record.save(proof, record.transport.encoded(record.readback(source)))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    closures = []
    try:
        console = helper.invoke(base, "entry", "preflight", 120)
        qualification = OUT / "PREFLIGHT.json"
        entry = OUT / "ENTRY"
        (entry / "drive").mkdir(parents=True)
        passed = qualification.is_file() and base.read(qualification)["passed"]
        extras = [*source, proof, console]
        if passed:
            record.save(entry / "drive/RESULT.json", qualification.read_bytes())
            extras.append(qualification)
        preflight = helper.publish(base, "hold", entry, extras)
        closures.append(preflight)
        if passed:
            for row in rows:
                label = row["label"]
                closures += run_case(base, helper, row, states[label], [*source, proof, preflight], deadline)
                if states[label]["reference"] == "technical_censor":
                    break
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(states))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({"references": states, "new_formal_tasks": 0}))
    helper.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", OUT / "OWNED_CHILD", *closures])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
