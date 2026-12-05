"""Run the common-grid development batch after the prior Phase wave closes."""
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
OUT = RUNS / "v2400_vertical_common_grid"
OLDER = RUNS / "v2396_vertical_static_dispatch"
VERTICAL = RUNS / "v2397_vertical_source_continuation"
DIAGNOSTIC = RUNS / "v2398_vertical_refusal_diagnostic"
ACTIVE = RUNS / "v2399_fixed_duration_ablation"
WAVE = "phase-v2400-vertical-common-grid"
NORTH, SOUTH = "north_south_full_pose", "south_north_full_pose"
METHODS = ("RP-CCR-GUIDED", "RPP", "DWA", "MPPI")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait_parent():
    expires = time.monotonic()+1800
    while not (ACTIVE / "QUEUE_EXIT").is_file():
        assert time.monotonic() < expires
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2399-fixed-duration"]).returncode == 0
        time.sleep(8)
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    owner = ACTIVE / "OWNED_CHILD"
    if owner.exists():
        for line in owner.read_text().splitlines():
            unit, pid, ticks, former_boot = line.split()
            stat = Path("/proc") / pid / "stat"
            if stat.is_file():
                assert former_boot != boot or stat.read_text().rsplit(")", 1)[1].split()[19] != ticks, unit


def prepare(base, helper, transport):
    record = base.record
    source_receipt = helper.receipt("phase-v2397-vertical-continuation-source")
    summary_receipt = helper.receipt("phase-v2397-vertical-continuation-summary")
    diagnosis_receipt = helper.receipt("phase-v2398-vertical-refusal-readout")
    old_source = VERTICAL / "SOURCE_READBACK.json"
    transport.bound_git(base, old_source, source_receipt)
    previous = VERTICAL / "ASSIGNMENTS.json"
    transport.bound_git(base, previous, summary_receipt)
    diagnostic_result = DIAGNOSTIC / "drive/RESULT.json"
    for path in (diagnostic_result, DIAGNOSTIC / "INPUTS.json"):
        transport.bound_git(base, path, diagnosis_receipt)
    confirmed = base.read(previous)
    assert all(confirmed[task]["REFERENCE"] == "arrival" for task in (NORTH, SOUTH))
    assert confirmed[NORTH]["DWA"] == "technical_censor"
    inherited = dict(base.read(old_source)["files"])
    for name, sha in base.read(DIAGNOSTIC / "INPUTS.json").items():
        assert inherited.setdefault(name, sha) == sha
    for name, sha in inherited.items():
        assert transport.digest(record, ROOT / name) == sha, name
    new = [HERE / name for name in ("PROTOCOL.md", "run.py", "dispatch.py")]
    for name in ("BUILD.json", "TASKS.json"):
        path = OUT / name
        record.save(path, (VERTICAL / name).read_bytes())
        new.append(path)

    pairs = {
        NORTH: (OLDER, "phase-v2396-vertical-static-north-south-full-pose-reference", source_receipt),
        SOUTH: (VERTICAL, "phase-v2397-vertical-continuation-south-north-full-pose-reference",
                helper.receipt("phase-v2397-vertical-continuation-south-north-full-pose-rp-ccr-guided")),
    }
    anchors = [old_source, previous, source_receipt, summary_receipt, diagnosis_receipt,
               diagnostic_result, DIAGNOSTIC / "INPUTS.json"]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for task, (parent, reference_tag, pair_receipt) in pairs.items():
        old_pair = VERTICAL / task / "PAIR_READBACK.json"
        transport.bound_git(base, old_pair, pair_receipt)
        pair = base.read(old_pair)
        ref_receipt = helper.receipt(reference_tag)
        reference = base.read(ref_receipt)
        assert reference["verified_blocks"] and reference["verified_members"]
        assert reference["release_id"] == pair["remote_reference_release_id"]
        assert reference["archive_sha256"] == pair["remote_reference_archive_sha256"]
        release = base.transport_api(f"{record.API}/releases/{reference['release_id']}")
        asset, = (row for row in release["assets"] if row["name"] == "ROUND.INDEX.json")
        raw = record.get_bytes(asset, token)
        assert record.transport.sha(raw) == reference["index_sha256"]
        index = json.loads(raw)
        assert index["sha256"] == reference["archive_sha256"]
        indexed = {row["name"]: row["sha256"] for row in index["members"]}
        for name, sha in pair["local_inputs"].items():
            assert indexed[name] == transport.digest(record, ROOT / name) == sha, name
        scope = OUT / task
        scope.mkdir()
        ref = parent / task / "REFERENCE"
        (scope / "REFERENCE").symlink_to(os.path.relpath(ref, scope), target_is_directory=True)
        path = scope / "PAIR_READBACK.json"
        record.save(path, old_pair.read_bytes())
        new.append(path)
        anchors.extend([ref_receipt, pair_receipt])

    source = OUT / "SOURCE_READBACK.json"
    with base.locks():
        record.sync(new, "Freeze the shared static fallback for the two verified vertical routes")
        proof = record.readback(new)
        for name, sha in proof["files"].items():
            assert inherited.setdefault(name, sha) == sha, name
        record.save(source, record.transport.encoded({
            "commit": proof["commit"], "files": inherited,
            "previous_source_release_id": base.read(source_receipt)["release_id"],
            "diagnostic_release_id": base.read(diagnosis_receipt)["release_id"],
        }))
    return [source, *new, *anchors]


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_parent()
    deadline = time.monotonic()+8920
    helper = load("phase_v2400_service", EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    transport = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transport.OUT, transport.HERE, transport.WAVE = OUT, HERE, WAVE
    transport.configure(base, helper)
    record = base.record
    record.transport.api = base.transport_api
    route = helper.load(EXP / "v2395_vertical_static_comparison/dispatch.py")
    route.OUT, route.METHODS = OUT, METHODS
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    meta = prepare(base, helper, transport)
    states = {key: dict.fromkeys(METHODS, "unexecuted") for key in (NORTH, SOUTH)}
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, NORTH, "preflight", 120)
        entry = OUT / "ENTRY"
        (entry / "drive").mkdir(parents=True)
        preflight = OUT / "PREFLIGHT.json"
        passed = preflight.is_file() and base.read(preflight)["passed"]
        inputs = [*meta, console, OUT / "QUEUE.once"]
        if passed:
            record.save(entry / "drive/RESULT.json", preflight.read_bytes())
            inputs.append(preflight)
        receipt = helper.publish(base, "source", entry, inputs)
        if passed:
            contract = [OUT / "TASKS.json", OUT / "SOURCE_READBACK.json", HERE / "PROTOCOL.md", receipt]
            for task in (NORTH, SOUTH):
                if not route.run_route(base, helper, task, states[task], contract, deadline):
                    break
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(states))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({
        "directions": states, "archived_references_reused": 2, "new_formal_tasks": 0,
    }))
    helper.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", OUT / "OWNED_CHILD", receipt])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
