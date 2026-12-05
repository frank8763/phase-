"""Run the two new static reference-gated queues and archive every outcome."""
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
OUT = RUNS / "v2395_vertical_static_comparison"
METHODS = ("REFERENCE", "RP-CCR-GUIDED", "RPP", "DWA", "MPPI")
WAVE = "phase-v2395-vertical-static"


def bind_reference(base, helper, task, scope, receipt):
    record = base.record
    drive = scope / "drive"
    proof = base.read(receipt)
    if not (drive / "RESULT.json").is_file() or not base.read(drive / "RESULT.json")["development_pose_arrival"]:
        return False
    assert all(base.read(drive / f"{audit}.json")["passed"] for audit in ("REPLAY", "INDEPENDENT_AUDIT", "TRACE_AUDIT"))
    release = base.transport_api(f"{record.API}/releases/{proof['release_id']}")
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    asset, = [item for item in release["assets"] if item["name"] == "ROUND.INDEX.json"]
    indexed = record.get_bytes(asset, token)
    assert record.transport.sha(indexed) == proof["index_sha256"]
    raw = json.loads(indexed)
    assert raw["sha256"] == proof["archive_sha256"]
    index = {item["name"]: item for item in raw["members"]}
    inputs = [drive / "vehicle" / name for name in ("SETUP.json", "INITIAL_STATE.npz", "scene_model.mjb", "SENSORS.json.gz")]
    inputs += [drive / name for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRACE_AUDIT.json")]
    bound = {str(p.relative_to(ROOT)): index[str(p.relative_to(ROOT))]["sha256"] for p in inputs}
    assert all(record.transport.sha((ROOT / name).read_bytes()) == digest for name, digest in bound.items())
    pair = OUT / task / "PAIR_READBACK.json"
    record.save(pair, record.transport.encoded({"remote_reference_release_id": proof["release_id"],
         "remote_reference_archive_sha256": proof["archive_sha256"], "local_inputs": bound}))
    with base.locks():
        record.sync([pair, receipt], f"Bind actual verified {task} reference for the four static candidates")
        record.readback([pair, receipt])
    return True


def run_route(base, helper, task, state, inputs, deadline):
    for method in METHODS:
        if time.monotonic()+960 > deadline:
            return False
        disk = int(subprocess.check_output(["du", "-s", "--block-size=1", str(OUT)], text=True).split()[0])
        if disk+384*1024**2 > 2*1024**3:
            return False
        state[method] = "technical_censor"
        drive_log = helper.invoke(base, task, method+"-drive", 660)
        scope = OUT / task / method
        drive = scope / "drive"
        files = [*inputs, drive_log]
        if method != "REFERENCE":
            files.append(OUT / task / "PAIR_READBACK.json")
            if (drive / "RESULT.json").is_file():
                audit_log = helper.invoke(base, task, method+"-audit", 120)
                files.append(audit_log)
                files += [drive / name for name in ("COMMON_GUARD_AUDIT.json", "CURVATURE_BANK_AUDIT.json") if (drive / name).is_file()]
        receipt = helper.publish(base, f"{task.replace('_', '-')}-{method.lower()}", scope, files)
        result = drive / "RESULT.json"
        if not result.is_file():
            return False
        if method == "REFERENCE":
            state[method] = "arrival" if base.read(result)["development_pose_arrival"] else "other_nonarrival"
            if not bind_reference(base, helper, task, scope, receipt):
                return True
        else:
            audits = ("INDEPENDENT_AUDIT", "REPLAY", "TRACE_AUDIT", "PAIR_AUDIT", "COMMON_GUARD_AUDIT", "CURVATURE_BANK_AUDIT")
            if not all((drive / f"{name}.json").is_file() and base.read(drive / f"{name}.json")["passed"] for name in audits):
                return False
            value = base.read(result)
            state[method] = ("arrival" if value["development_pose_arrival"] else "safety_refusal"
                if value["termination"] == "COMMON_STATIC_PREDICTION_AND_BRAKE_REFUSED" else "other_nonarrival")
    return True


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+9000
    spec = importlib.util.spec_from_file_location("phase_v2395_static_service", ROOT / "experiments/v2371_b_shifted_phase_pairs/dispatch.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    base = helper.load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    prior = helper.receipt("phase-v2394-vertical-course-readout")
    geometry = RUNS / "v2394_north_south_static_course/drive/RESULT.json"
    assert record.transport.sha(geometry.read_bytes()) == base.read(prior)["git_readback"]["files"][str(geometry.relative_to(ROOT))]
    paths = base.read(geometry)["cases"]
    assert all(item["status"] == "PLANNED_FULL_POSE" and item["continuous_clearance_m"] >= .26 for item in paths)
    definitions = {item["task"]["task_id"]: item["task"] for item in paths}
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    tasks = OUT / "TASKS.json"
    record.save(tasks, record.transport.encoded({"tasks": definitions}))
    original = RUNS / "v2330_static_terminal_alignment"
    build = OUT / "BUILD.json"
    record.save(build, (original / "BUILD.json").read_bytes())
    binary = ROOT / base.read(build)["binary_path"]
    assert record.transport.sha(binary.read_bytes()) == base.read(build)["binary_sha256"]
    modules = ROOT / "experiments"
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "dispatch.py")] + [prior, geometry, tasks, build, binary]
    source += [modules / name for name in ("v2330_static_terminal_alignment/run_aligned.py", "v2330_static_terminal_alignment/paired_drive.py",
                 "v2327_global_static_curvature_bank/run_bank.py", "v2326_global_static_bound_allocator/run_fixed.py")]
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    states = {task: {method: "unexecuted" for method in METHODS} for task in definitions}
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, next(iter(definitions)), "REFERENCE-preflight", 90)
        entry = OUT / "PREFLIGHT.json"
        if not entry.is_file() or not base.read(entry)["passed"]:
            helper.publish(base, "entry", OUT / "ENTRY", [*source, console])
            return
        proof = OUT / "SOURCE_READBACK.json"
        with base.locks():
            record.sync([*source, entry], "Freeze the two full vertical static courses and common qualification")
            record.save(proof, record.transport.encoded(record.readback([*source, entry])))
        for task, rows in states.items():
            if not run_route(base, helper, task, rows, [tasks, proof, HERE / "PROTOCOL.md"], deadline):
                break
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(states))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({"directions": states, "new_formal_tasks": 0}))
    helper.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", tasks, proof])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
