"""Freeze the new rescue bank and causal waiting screen at the existing stops."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2609-vertical-geometry-timing-salvage"
PARENT = RUNS / "v2606_vertical_continuation_readback_recovery"
PARENT_TAG = "phase-v2606-vertical-continuation-readback-recovery"
BASELINE = RUNS / "v2608_vertical_second_stop_readback_recovery"
BASELINE_TAG = "phase-v2608-vertical-second-stop-readback-recovery"
CURVATURES = (-.70, -.50, -.25, 0., .25, .50, .70)
SPEEDS = (.05, .08)
ARC_LENGTHS = (300, 600, 900, 1600)
WAITS = (0, 400, 800, 1200, 1600, 2000, 2200, 2600, 3000, 3400, 3800, 4400, 5200, 6000, 6600)
DWA_LENGTHS = (800, 1600)


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PARENT, BASELINE):
        assert (scope / "QUEUE.once").is_file()
        verify_closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    baseline_receipt = helper.receipt(f"{BASELINE_TAG}-readout")
    manifest = BASELINE / "SOURCE_READBACK.json"
    baseline = BASELINE / "drive/RESULT.json"
    for path in (manifest, baseline):
        binder.bound_git(base, path, baseline_receipt)
    assert base.read(baseline)["completed"]
    originals = EXP / "v2604_vertical_stopped_native_continuation/dispatch.py"
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    sources.extend((manifest, baseline, baseline_receipt, originals))
    inherited = base.read(manifest)["files"]
    for label in ("west-rpp", "west-dwa"):
        drive = PARENT / label / "drive"
        receipt = helper.receipt(f"{PARENT_TAG}-{label}-physical")
        reports = tuple(drive / (name + ".json") for name in (
            "RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT"))
        for path in reports:
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
        sources.extend((receipt, *reports))
        indexed = indexer.indexed_members(base, receipt, token)
        for filename in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json",
                         "CONTACTS.json.gz", "SENSORS.json.gz"):
            path = drive / "vehicle" / filename
            key = str(path.relative_to(ROOT))
            assert indexed[key] == inherited[key]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = sorted(set(sources + [once]))
    original_api = record.transport.api

    def read_api(route, *, value=None):
        for attempt in range(4):
            try:
                return original_api(route, value=value)
            except RuntimeError as error:
                if value is not None or "/git/blobs/" not in route or attempt == 3:
                    raise
                if not any(status in str(error) for status in ("EOF", "HTTP 502", "HTTP 503", "HTTP 504")):
                    raise
                time.sleep(2 ** attempt)

    record.transport.api = read_api
    try:
        freeze(base, record, sources, "Freeze the common arc bank and causal waiting candidates at the measured stops",
               remote, inherited)
    finally:
        record.transport.api = original_api
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 900)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    receipt = helper.publish(base, "readout", OUT, [*sources, remote, console, OUT / "OWNED_CHILD"])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, receipt)
    assert base.read(result)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
