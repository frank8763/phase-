"""Bind the censored west DWA tape and diagnose the original reserve failure."""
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
CAPTURE = EXP / "v2711_north_paired_methods"
PRIOR = RUNS / "v2710_north_dynamic_moving_reference"
FAILED = RUNS / CAPTURE.name
ZERO = RUNS / "v2706_north_dynamic_native_zero"
ROOT_TICKS = {"horizontal_east_limit": 7665, "horizontal_west_limit": 7675}
WAVE = "phase-v2714-north-dwa-reserve-diagnosis"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    ctl = ["systemctl", "--user", "is-active", "--quiet"]
    upstream = ("phase-v2712-north-paired-reset-departure", "phase-v2713-north-paired-claim-readout")
    while any(subprocess.run([*ctl, unit]).returncode == 0 for unit in upstream):
        time.sleep(10)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = helper.load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = helper.load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    original_api = base.transport_api

    def retry_blob_read(route, *, value=None):
        for attempt in range(3):
            try:
                return original_api(route, value=value)
            except subprocess.TimeoutExpired:
                if value is not None or "/git/blobs/" not in route or attempt == 2:
                    raise
                time.sleep(2 * (attempt + 1))

    base.transport_api = record.transport.api = retry_blob_read
    helper.load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(FAILED)
    parent = helper.receipt("phase-v2711-north-paired-methods-summary")
    summary = FAILED / "SUMMARY/drive/RESULT.json"
    binder.bound_git(base, summary, parent)
    assert base.read(summary)["arms"]["west-dwa"]["classification"] == "technical_censor"
    receipt = helper.receipt("phase-v2711-north-paired-methods-west-dwa")
    drive = FAILED / "west-dwa/drive"
    terminal = drive / "FAILURE.json"
    original_audit = drive / "INDEPENDENT_AUDIT.json"
    replay = drive / "REPLAY.json"
    manifest = FAILED / "SOURCE_READBACK.json"
    console = FAILED / "west-dwa-capture.console"
    source = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    reports = [terminal, original_audit, replay, manifest, console, drive / "DECISIONS.jsonl", drive / "NATIVE_REPLIES.jsonl"]
    for path in reports:
        binder.bound_git(base, path, receipt)
    assert base.read(replay)["passed"] and base.read(replay)["replay_native"] == 18035
    assert "(9035, 12435, 0.0, -0.020250685787239292)" in console.read_text()
    inherited = dict(base.read(manifest)["files"])
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    index = indexer.indexed_members(base, receipt, token)
    for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json",
                 "SENSORS.json.gz", "CONTACTS.json.gz"):
        path = str((drive / "vehicle" / name).relative_to(ROOT))
        inherited[path] = index[path]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source.extend((once, summary, parent, receipt, *reports))
    frozen = OUT / "SOURCE_READBACK.json"
    freeze(base, record, source, "Freeze saved-tape diagnosis of the north west DWA reserve", frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        journal = helper.invoke(base, "west-dwa", "diagnose", 600)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    proof = helper.publish(base, "readout", OUT, [*source, frozen, journal, OUT / "OWNED_CHILD"])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, proof)
    assert base.read(result)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
