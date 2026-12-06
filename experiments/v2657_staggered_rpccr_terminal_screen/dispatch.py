"""Bind the V2656 physical records to one saved-state terminal screen."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PREVIOUS = RUNS / "v2656_staggered_rpccr_physical_continuation"
REFERENCE = PREVIOUS / "rpccr/drive"
WAVE = "phase-v2657-staggered-rpccr-terminal-screen"
SPEEDS = (.04, -.04, .06)
DURATIONS = (160, 320, 480, 640)


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (PREVIOUS / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2656-staggered-rpccr-physical-continuation.service"]).returncode:
            raise RuntimeError("V2656 stopped before its owned terminal state")
        time.sleep(3)
    assert (PREVIOUS / "QUEUE.once").is_file()
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PREVIOUS)

    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    receipt = helper.receipt("phase-v2656-staggered-rpccr-physical-continuation-rpccr-physical")
    manifest = PREVIOUS / "SOURCE_READBACK.json"
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    sources.append(receipt)
    anchors = [manifest, *(REFERENCE / name for name in (
        "RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "CAUSAL_AUDIT.json",
        "TRAJECTORY_AUDIT.json", "SIGNED_BLOCKS.jsonl"))]
    for path in anchors:
        binder.bound_git(base, path, receipt)
    sources.extend(anchors)
    result = base.read(REFERENCE / "RESULT.json")
    assert result["passed"] and result["classification"] == "other_nonarrival"
    assert result["termination"] == "schedule_complete" and result["replay_error"] == 0.
    assert result["terminal_distance_m"] <= .45 and result["terminal_heading_rad"] > .15
    inherited = base.read(manifest)["files"]
    indexed = indexer.indexed_members(base, receipt, token)
    for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz",
                 "SENSORS.json.gz", "BODY_COMMANDS.json", "CONTACTS.json.gz"):
        path = str((REFERENCE / "vehicle" / name).relative_to(ROOT))
        inherited[path] = indexed[path]
    for path, sha in inherited.items():
        assert binder.digest(record, ROOT / path) == sha, path

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sources, "Freeze the same prespecified terminal correction from the actual RP-CCR stopped frame", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 300)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    selection = OUT / "drive/CORRECTION_REQUESTS.json"
    extras = [selection] if selection.is_file() else []
    archive = helper.publish(base, "readout", OUT, [*sources, remote, console, OUT / "OWNED_CHILD", *extras])
    for path in (OUT / "drive/RESULT.json", *extras):
        binder.bound_git(base, path, archive)
    assert base.read(OUT / "drive/RESULT.json")["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
