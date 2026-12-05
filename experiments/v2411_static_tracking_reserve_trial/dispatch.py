"""Admit the new route references and run the four methods only on certified routes."""
from datetime import datetime, timezone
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
OUT = RUNS / "v2411_static_tracking_reserve_trial"
GEOMETRY = RUNS / "v2410_static_tracking_reserve"
BASE = RUNS / "v2400_vertical_common_grid"
WAVE = "phase-v2411-static-tracking-reserve"
DIRECTIONS = ("north_south_full_pose", "south_north_full_pose")
METHODS = ("RP-CCR-GUIDED", "RPP", "DWA", "MPPI")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bind_certificate(base, path, reference_receipt):
    record = base.record
    previous = base.read(reference_receipt)
    release = base.transport_api(f"{record.API}/releases/{previous['release_id']}")
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    asset, = [item for item in release["assets"] if item["name"] == "ROUND.INDEX.json"]
    raw = record.get_bytes(asset, token)
    assert record.transport.sha(raw) == previous["index_sha256"]
    index = json.loads(raw)
    assert index["sha256"] == previous["archive_sha256"]
    digests = {row["name"]: row["sha256"] for row in index["members"]}
    drive = path / "REFERENCE/drive"
    inputs = [drive / name for name in ("RESULT.json", "DECISIONS.jsonl", "REPLAY.json",
                                       "INDEPENDENT_AUDIT.json", "TRACE_AUDIT.json")]
    inputs += [drive / "vehicle" / name for name in ("SETUP.json", "BODY_COMMANDS.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz")]
    checks = {str(p.relative_to(ROOT)): record.transport.sha(p.read_bytes()) for p in inputs}
    assert all(digests[name] == digest for name, digest in checks.items())
    output = path / "CERTIFICATE_INPUTS.json"
    record.save(output, record.transport.encoded(checks))
    return output


def run_reference(base, helper, original, task, row, shared, deadline):
    record = base.record
    assert not (OUT / task).exists()
    if time.monotonic()+1380 > deadline:
        return []
    size = int(subprocess.check_output(["du", "-s", "--block-size=1", str(OUT)], text=True).split()[0])
    if size+384*1024**2 > 2*1024**3:
        return []
    row["reference"] = "technical_censor"
    console = helper.invoke(base, task, "REFERENCE-drive", 660)
    scope = OUT / task
    ref = scope / "REFERENCE"
    tag = task.replace("_", "-")
    receipt = helper.publish(base, f"{tag}-reference", ref, [*shared, console])
    if not original.bind_reference(base, helper, task, ref, receipt):
        result = ref / "drive/RESULT.json"
        if result.is_file():
            row["reference"] = "other_nonarrival"
        return [receipt]
    row["reference"] = "arrival"
    inputs = bind_certificate(base, scope, receipt)
    certificate = scope / "CERTIFICATE"
    (certificate / "drive").mkdir(parents=True)
    log = helper.invoke(base, task, "certificate", 360)
    proof = helper.publish(base, f"{tag}-certificate", certificate, [*shared, receipt, inputs, log])
    result = certificate / "drive/RESULT.json"
    if result.is_file():
        check = base.read(result)
        row["reference_certificate"] = "pass" if check["reference_gate_passed"] else "rejected"
    else:
        row["reference_certificate"] = "technical_censor"
    return [receipt, proof]


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    assert (RUNS / "v2409_joint_and_reference_readout/QUEUE_EXIT").read_text().strip() == "0"
    assert (GEOMETRY / "QUEUE_EXIT").read_text().strip() == "0"
    deadline = time.monotonic()+8940
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    transport = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transport.OUT, transport.HERE, transport.WAVE = OUT, HERE, WAVE
    transport.configure(base, helper)
    record = base.record
    record.transport.api = base.transport_api
    original = helper.load(EXP / "v2395_vertical_static_comparison/dispatch.py")
    original.OUT, original.METHODS = OUT, METHODS
    geometry = GEOMETRY / "drive/RESULT.json"
    source = [EXP / "v2410_static_tracking_reserve" / name for name in ("PROTOCOL.md", "screen.py")]
    source += [GEOMETRY / name for name in ("QUEUE.once", "OWNED_CHILD", "QUEUE_EXIT")]
    geometry_receipt = helper.publish(base, "geometry", GEOMETRY, source)
    transport.bound_git(base, geometry, geometry_receipt)
    old_source = BASE / "SOURCE_READBACK.json"
    old_receipt = helper.receipt("phase-v2400-vertical-common-grid-source")
    transport.bound_git(base, old_source, old_receipt)
    prior = base.read(old_source)["files"]
    for name, sha in prior.items():
        assert transport.digest(record, ROOT / name) == sha, name
    certificate_reference = RUNS / "v2408_vertical_reference_certificate/drive/RESULT.json"
    cert_receipt = helper.receipt("phase-v2408-vertical-reference-certificate-readout")
    transport.bound_git(base, certificate_reference, cert_receipt)
    data = base.read(geometry)
    assert data["registered_design_floor_m"] == .30
    assert [item["task"]["task_id"] for item in data["cases"]] == list(DIRECTIONS)
    registered = {item["task"]["task_id"]: item["task"] for item in data["cases"]
                  if item["status"] == "PLANNED_FULL_POSE" and item["continuous_clearance_m"] >= .30}
    assert registered
    prior_tasks = base.read(BASE / "TASKS.json")["tasks"]
    for key, task in registered.items():
        for name in ("start_xy", "goal_xy", "start_yaw", "goal_yaw", "seed", "pose_stop_radius_m", "stop_native"):
            assert prior_tasks[key][name] == task[name]
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    tasks, build = (OUT / name for name in ("TASKS.json", "BUILD.json"))
    record.save(tasks, record.transport.encoded({"tasks": registered}))
    record.save(build, (BASE / "BUILD.json").read_bytes())
    dependencies = [EXP / name for name in ("v2408_vertical_reference_certificate/screen.py",
                    "v2385_shifted_certificates_attribution/screen.py", "v855_renewal_worker/actuator_commands.py")]
    code = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    bind = [tasks, build, geometry, geometry_receipt, old_source, old_receipt, cert_receipt, *dependencies, *code]
    freeze = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    states = {task: {"reference": "unexecuted", "reference_certificate": "unexecuted",
                     "candidates": dict.fromkeys(METHODS, "unexecuted")} for task in DIRECTIONS}
    with base.locks():
        record.sync(bind, "Freeze new vertical routes with extra tracking reserve")
        latest = record.readback(bind)
        for name, sha in latest["files"].items():
            assert prior.setdefault(name, sha) == sha, name
        record.save(freeze, record.transport.encoded({"commit": latest["commit"], "files": prior}))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    closures = []
    try:
        console = helper.invoke(base, next(iter(registered)), "REFERENCE-preflight", 120)
        entry = OUT / "ENTRY"
        (entry / "drive").mkdir(parents=True)
        first = OUT / "PREFLIGHT.json"
        passed = first.is_file() and base.read(first)["passed"]
        extra = [freeze, *bind, console]
        if passed:
            record.save(entry / "drive/RESULT.json", first.read_bytes())
            extra.append(first)
        receipt = helper.publish(base, "source", entry, extra)
        closures.append(receipt)
        if passed:
            shared = [tasks, freeze, HERE / "PROTOCOL.md", receipt]
            for task in registered:
                row = states[task]
                current = run_reference(base, helper, original, task, row, shared, deadline)
                closures += current
                if row["reference_certificate"] == "pass":
                    if not original.run_route(base, helper, task, row["candidates"], [*shared, current[-1]], deadline):
                        break
                elif row["reference"] == "technical_censor" or row["reference_certificate"] == "technical_censor":
                    break
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(states))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({
        "directions": states, "new_formal_tasks": 0,
    }))
    helper.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", OUT / "OWNED_CHILD", *closures])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
