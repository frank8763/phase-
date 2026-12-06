"""Read back dynamic source, root records and corrected map before native queries."""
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
MAP = RUNS / "v2663_vertical_common_dynamic_grid"
PARENT = RUNS / "v2599_vertical_native_matched_commitment"
GEOMETRY = RUNS / "v2625_vertical_rpccr_tracking_transfer_geometry"
TRACKER = RUNS / "v2626_vertical_rpccr_fixed_tracker_pair"
TRANSFER = RUNS / "v2627_vertical_rpccr_tracker_transfer_physical"
ROOTS = {"east": 17315, "west": 12515}
WAVE = "phase-v2664-vertical-native-postcross-entry"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (MAP / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2663-vertical-common-dynamic-grid.service"]).returncode:
            raise RuntimeError("The dynamic grid worker has no owned terminal result")
        time.sleep(5)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (MAP, PARENT, GEOMETRY, TRACKER, TRANSFER):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    geometry = helper.receipt("phase-v2625-vertical-rpccr-tracking-transfer-geometry-readout")
    tracker = helper.receipt("phase-v2626-vertical-rpccr-fixed-tracker-pair-readout")
    corrected = helper.receipt("phase-v2663-vertical-common-dynamic-grid-readout")
    native = helper.receipt("phase-v2644-staggered-signed-native-entry-readout")
    paths = [(GEOMETRY / "drive/RESULT.json", geometry),
             (TRACKER / "drive/RESULT.json", tracker),
             (TRACKER / "SOURCE_READBACK.json", tracker),
             (MAP / "drive/RESULT.json", corrected),
             (MAP / "drive/PUBLIC_STATIC_GRID.json", corrected),
             (MAP / "SOURCE_READBACK.json", corrected),
             (EXP / "v2644_staggered_signed_native_entry/run.py", native),
             (EXP / "v2644_staggered_signed_native_entry/dispatch.py", native)]
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    for path, receipt in paths:
        binder.bound_git(base, path, receipt)
        sources.extend((path, receipt))
    inherited = base.read(TRACKER / "SOURCE_READBACK.json")["files"]
    for name, sha in base.read(MAP / "SOURCE_READBACK.json")["files"].items():
        assert inherited.setdefault(name, sha) == sha, name
    assert base.read(MAP / "drive/RESULT.json")["completed"]
    for phase, tick in ROOTS.items():
        transferred = TRANSFER / phase / "drive/RESULT.json"
        physical = helper.receipt(f"phase-v2627-vertical-rpccr-tracker-transfer-physical-{phase}-physical")
        binder.bound_git(base, transferred, physical)
        assert base.read(transferred)["classification"] == "strict_arrival"
        sources.extend((transferred, physical))
        original = helper.receipt(f"phase-v2599-vertical-native-matched-commitment-{phase}-rp-ccr-physical")
        scope = PARENT / f"{phase}-rp-ccr/drive"
        report = scope / "RESULT.json"
        binder.bound_git(base, report, original)
        assert base.read(report)["physical_steps"] == tick
        index = indexer.indexed_members(base, original, token)
        for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json",
                     "SENSORS.json.gz", "CONTACTS.json.gz"):
            path = str((scope / "vehicle" / name).relative_to(ROOT))
            assert inherited.setdefault(path, index[path]) == index[path]
        sources.extend((original, report))
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sorted(set(sources)), "Freeze two measured dynamic roots and the corrected common native map", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 600)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    archive = helper.publish(base, "readout", OUT, [*set(sources), remote, console, OUT / "OWNED_CHILD"])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, archive)
    assert base.read(result)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
