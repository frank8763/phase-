"""Freeze V2322 and independently close each terminal archive on GitHub."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2322_static_paired_validation"
spec = importlib.util.spec_from_file_location(
    "phase_static_transport", ROOT / "experiments/v2283_rpp_parameter_binding/publish.py")
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)
SNAPSHOT = [HERE / file for file in ("PROTOCOL.md", "prepare.py", "run.py", "queue.sh", "publish.py")]
SNAPSHOT += [OUT / file for file in ("TASKS.json", "GEOMETRY.json", "PREFLIGHT.jsonl")]
NAMES = ("RESULT.json", "FAILURE.json", "REPLAY.json", "INDEPENDENT_AUDIT.json",
         "TRACE_AUDIT.json", "PAIR_AUDIT.json", "CAPABILITY_SUMMARY.json")


def read(path):
    return json.loads(path.read_text())


def source():
    prior = read(ROOT / "runs/v2303_narrow_four_methods/SOURCE_READBACK.json")["files"]
    for name, sha in prior.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == sha, name
    preflight = [json.loads(line) for line in (OUT / "PREFLIGHT.jsonl").read_text().splitlines()]
    assert [row["method"] for row in preflight] == ["REFERENCE", "RPP", "DWA", "MPPI", "RP-CCR"]
    assert all(row["passed"] and row["physical_steps"] == 0 for row in preflight)
    paths = SNAPSHOT + [ROOT / "experiments/phase_cpu_partition/launch.sh"]
    record.sync(paths, "Freeze two new paired Phase static development tasks")
    proof = record.readback(paths + [ROOT / name for name in prior])
    record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(proof))


def close(task, method):
    scope = OUT / task / method
    terminal = scope / "drive"
    tag = f"phase-v2322-{task.replace('_', '-')}-{method.lower()}-20261205"
    evidence = [terminal / name for name in NAMES if (terminal / name).is_file()]
    assert any(p.name in NAMES[:2] for p in evidence)
    source_receipt = OUT / "SOURCE_READBACK.json"
    pair = OUT / task / "PAIR_READBACK.json"
    inputs = [pair] if method != "REFERENCE" else []
    record.sync(evidence + [source_receipt, *inputs], f"Record Phase static {task} {method}")
    base_api = record.transport.api

    def static_release(endpoint, *args, **kwargs):
        if endpoint == f"{record.API}/releases":
            kwargs["value"]["body"] = f"V2322 static paired development. {task}, {method}."
        return base_api(endpoint, *args, **kwargs)

    record.transport.api = static_release
    try:
        record.archive(scope, tag, extra=[*SNAPSHOT, source_receipt, *inputs, *evidence])
    finally:
        record.transport.api = base_api

    if method != "REFERENCE" or not (terminal / "RESULT.json").is_file():
        return
    result = read(terminal / "RESULT.json")
    if not (result["development_pose_arrival"] and result["final_stop_complete"]):
        return
    assert all(read(terminal / name)["passed"]
               for name in ("TRACE_AUDIT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json"))
    remote = read(ROOT / "runs" / f"{tag}-transport/REMOTE_CLOSURE.json")
    assert remote["verified_members"] > 0 and remote["verified_blocks"] > 0
    inputs = evidence + [terminal / "vehicle" / file for file in (
        "SETUP.json", "INITIAL_STATE.npz", "scene_model.mjb", "SENSORS.json.gz")]
    record.save(pair, record.transport.encoded({
        "remote_reference_release_id": remote["release_id"],
        "remote_reference_archive_sha256": remote["archive_sha256"],
        "local_inputs": {str(path.relative_to(ROOT)): record.transport.sha(path.read_bytes()) for path in inputs},
    }))


def main():
    assert os.sched_getaffinity(0) == {5}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("source", "close"))
    parser.add_argument("task", nargs="?")
    parser.add_argument("method", nargs="?")
    args = parser.parse_args()
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.stage == "source":
            source()
        else:
            close(args.task, args.method)


if __name__ == "__main__":
    main()
