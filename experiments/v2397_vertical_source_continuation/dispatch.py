"""Run the unused vertical assignments after repairing source coverage."""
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
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / "v2397_vertical_source_continuation"
PRIOR = RUNS / "v2396_vertical_static_dispatch"
WAVE = "phase-v2397-vertical-continuation"
NORTH, SOUTH = "north_south_full_pose", "south_north_full_pose"
METHODS = ("REFERENCE", "RP-CCR-GUIDED", "RPP", "DWA", "MPPI")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def assert_prior_closed():
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "0"
    assert (PRIOR / "QUEUE.once").is_file()
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for line in (PRIOR / "OWNED_CHILD").read_text().splitlines():
        unit, pid, ticks, original_boot = line.split()
        stat = Path("/proc") / pid / "stat"
        try:
            live_ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
        except FileNotFoundError:
            continue
        assert original_boot != boot or live_ticks != ticks, unit


def digest(record, path):
    return record.transport.sha(path.read_bytes())


def bound_git(base, path, receipt):
    proof = base.read(receipt)
    assert proof["verified_blocks"] and proof["verified_members"]
    assert digest(base.record, path) == proof["git_readback"]["files"][str(path.relative_to(ROOT))]
    return proof


def prepare(base, helper):
    record = base.record
    aligned_source = RUNS / "v2330_static_terminal_alignment/SOURCE_READBACK.json"
    aligned_receipt = helper.receipt("phase-v2330-west-east-aligned-dwa")
    bound_git(base, aligned_source, aligned_receipt)
    inherited = dict(base.read(aligned_source)["files"])
    assert inherited.pop("docs/PHASE_20261205_OVERNIGHT.md")
    assert len(inherited) == 191
    for name, sha in inherited.items():
        assert digest(record, ROOT / name) == sha, name

    prior_summary = helper.receipt("phase-v2396-vertical-static-summary")
    bound_git(base, PRIOR / "ASSIGNMENTS.json", prior_summary)
    previous = base.read(PRIOR / "ASSIGNMENTS.json")
    assert previous[NORTH] == {"REFERENCE": "arrival", "RP-CCR-GUIDED": "safety_refusal",
                               "RPP": "safety_refusal", "DWA": "technical_censor", "MPPI": "unexecuted"}
    assert previous[SOUTH] == dict.fromkeys(METHODS, "unexecuted")
    for name in ("TASKS.json", "SOURCE_READBACK.json"):
        bound_git(base, PRIOR / name, prior_summary)
    original_source = base.read(PRIOR / "SOURCE_READBACK.json")["files"]
    for name, sha in original_source.items():
        assert digest(record, ROOT / name) == sha, name
        assert inherited.setdefault(name, sha) == sha, name
    for name in ("TASKS.json", "BUILD.json"):
        record.save(OUT / name, (PRIOR / name).read_bytes())

    old_pair = PRIOR / NORTH / "PAIR_READBACK.json"
    rpp_receipt = helper.receipt("phase-v2396-vertical-static-north-south-full-pose-rpp")
    bound_git(base, old_pair, rpp_receipt)
    pair_proof = base.read(old_pair)
    for name, sha in pair_proof["local_inputs"].items():
        assert digest(record, ROOT / name) == sha, name
    north_receipt = helper.receipt("phase-v2396-vertical-static-north-south-full-pose-reference")
    reference = base.read(north_receipt)
    assert reference["release_id"] == pair_proof["remote_reference_release_id"]
    assert reference["archive_sha256"] == pair_proof["remote_reference_archive_sha256"]
    release = base.transport_api(f"{record.API}/releases/{reference['release_id']}")
    asset, = [row for row in release["assets"] if row["name"] == "ROUND.INDEX.json"]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    index = record.get_bytes(asset, token)
    assert record.transport.sha(index) == reference["index_sha256"]
    assert json.loads(index)["sha256"] == reference["archive_sha256"]
    members = {row["name"]: row for row in json.loads(index)["members"]}
    drive = PRIOR / NORTH / "REFERENCE/drive"
    journal = drive / "DECISIONS.jsonl"
    assert digest(record, journal) == members[str(journal.relative_to(ROOT))]["sha256"]
    with journal.open() as stream:
        first = json.loads(stream.readline())
    with gzip.open(drive / "vehicle/SENSORS.json.gz") as stream:
        assert first["receipt"] == json.load(stream)[0]

    scope = OUT / NORTH
    scope.mkdir()
    (scope / "REFERENCE").symlink_to(os.path.relpath(drive.parent, scope), target_is_directory=True)
    pair = scope / "PAIR_READBACK.json"
    record.save(pair, old_pair.read_bytes())
    packet = OUT / "FIRST_PACKET.json"
    record.save(packet, record.transport.encoded(first))
    code = [HERE / name for name in ("PROTOCOL.md", "run.py", "dispatch.py")]
    code += [EXP / "v2371_b_shifted_phase_pairs/dispatch.py", EXP / "v2323_global_static_pair/dispatch.py"]
    additions = [*code, OUT / "TASKS.json", OUT / "BUILD.json", pair, packet]
    with base.locks():
        record.sync(additions, "Freeze vertical continuation and the verified first measured packet")
        new_source = record.readback(additions)
        for name, sha in new_source["files"].items():
            assert inherited.setdefault(name, sha) == sha, name
        source = OUT / "SOURCE_READBACK.json"
        record.save(source, record.transport.encoded({
            "commit": new_source["commit"], "files": inherited,
            "inherited_source_release_id": base.read(aligned_receipt)["release_id"],
            "first_packet_release_id": reference["release_id"],
            "first_packet_journal_sha256": digest(record, journal),
        }))
    anchors = [aligned_source, aligned_receipt, prior_summary, rpp_receipt, north_receipt]
    return previous, [source, *additions, *anchors]


def configure(base, helper):
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    invoke = helper.invoke
    helper.invoke = lambda base, task, stage, seconds: invoke(base, task.replace("_", "-"), stage, seconds)
    record = base.record

    def publish(base, label, scope, extra):
        drive = scope / "drive"
        drive.mkdir(parents=True, exist_ok=True)
        if not any((drive / name).is_file() for name in base.NAMES[:2]):
            record.save(drive / "FAILURE.json", record.transport.encoded({"stage": label, "terminal_record_present": False}))
        evidence = [drive / name for name in base.NAMES if (drive / name).is_file()]
        payload = [*evidence, *extra]
        tag = f"{WAVE}-{label.lower()}"

        def describe(route, *, value=None):
            if route == f"{record.API}/releases":
                value["body"] = "Phase paired vertical static development. Formal denominators are unchanged."
            return base.transport_api(route, value=value)

        with base.locks():
            record.transport.api = describe
            try:
                record.sync(payload, f"Record vertical static continuation for {label}")
                record.archive(scope, f"{tag}-20261206", extra=payload)
            finally:
                record.transport.api = base.transport_api
        return helper.receipt(tag)

    helper.publish = publish


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 8920
    assert_prior_closed()
    helper = load("phase_v2397_service", EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    configure(base, helper)
    prior_runner = load("phase_v2397_route", EXP / "v2395_vertical_static_comparison/dispatch.py")
    prior_runner.OUT = OUT
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    states, evidence = prepare(base, helper)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    entry = OUT / "ENTRY"
    (entry / "drive").mkdir(parents=True)
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, NORTH, "callbacks", 120)
        check = OUT / "CALLBACKS.json"
        extra = [*evidence, console, OUT / "QUEUE.once"]
        passed = check.is_file() and base.read(check)["passed"]
        if passed:
            record.save(entry / "drive/RESULT.json", check.read_bytes())
            extra.append(check)
        closure = helper.publish(base, "source", entry, extra)
        if passed:
            inputs = [OUT / "TASKS.json", OUT / "SOURCE_READBACK.json", HERE / "PROTOCOL.md", closure]
            prior_runner.METHODS = ("MPPI",)
            if prior_runner.run_route(base, helper, NORTH, states[NORTH], inputs, deadline):
                prior_runner.METHODS = METHODS
                prior_runner.run_route(base, helper, SOUTH, states[SOUTH], inputs, deadline)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(states))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({
        "directions": states, "source_callbacks_passed": passed, "new_formal_tasks": 0,
    }))
    helper.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", OUT / "OWNED_CHILD", closure])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
