"""Bind prior RP-CCR physical roots for one frozen tracker transfer pair."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2626-vertical-rpccr-fixed-tracker-pair"
PARENT = RUNS / "v2599_vertical_native_matched_commitment"
TRACKER = RUNS / "v2622_vertical_rpp_preentry_tracking"
TRANSFER = RUNS / "v2623_vertical_preentry_tracking_physical"
GEOMETRY = RUNS / "v2625_vertical_rpccr_tracking_transfer_geometry"
TRACKER_SOURCE = EXP / TRACKER.name
ROOTS = {"east": 17315, "west": 12515}
CAP, STOP = 9000, 2200
SPEED, RESPONSE_LENGTH = .08, .18


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PARENT, TRACKER, TRANSFER, GEOMETRY):
        assert (scope / "QUEUE.once").is_file()
        verify_closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    tracker_receipt = helper.receipt("phase-v2622-vertical-rpp-preentry-tracking-readout")
    geometry = helper.receipt("phase-v2625-vertical-rpccr-tracking-transfer-geometry-readout")
    arrival = helper.receipt("phase-v2623-vertical-preentry-tracking-physical-physical")
    source_manifest = TRACKER / "SOURCE_READBACK.json"
    tracker_result = TRACKER / "drive/RESULT.json"
    geometry_result = GEOMETRY / "drive/RESULT.json"
    measured = TRANSFER / "drive/RESULT.json"
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    for receipt, paths in ((tracker_receipt, [source_manifest, tracker_result, TRACKER_SOURCE / "run.py",
                                             TRACKER_SOURCE / "dispatch.py"]),
                           (geometry, [geometry_result]), (arrival, [measured])):
        sources.extend((receipt, *paths))
        for path in paths:
            binder.bound_git(base, path, receipt)
    selected = base.read(tracker_result)["selected"]
    assert (selected["speed_m_s"], selected["response_length_m"]) == (SPEED, RESPONSE_LENGTH)
    assert base.read(measured)["classification"] == "strict_arrival"
    inherited = base.read(source_manifest)["files"]
    for phase, count in ROOTS.items():
        receipt = helper.receipt(f"phase-v2599-vertical-native-matched-commitment-{phase}-rp-ccr-physical")
        drive = PARENT / f"{phase}-rp-ccr/drive"
        reports = [drive / (name + ".json") for name in (
            "RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
        sources.extend((receipt, *reports))
        for path in reports:
            binder.bound_git(base, path, receipt)
        assert all(base.read(path)["passed"] for path in reports)
        assert base.read(reports[0])["physical_steps"] == count
        indexed = indexer.indexed_members(base, receipt, token)
        for filename in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz",
                         "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz"):
            relative = str((drive / "vehicle" / filename).relative_to(ROOT))
            inherited[relative] = indexed[relative]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    original_api = record.transport.api

    def retry_blob_read(route, *, value=None):
        for attempt in range(4):
            try:
                return original_api(route, value=value)
            except RuntimeError as error:
                retryable = any(code in str(error) for code in ("EOF", "HTTP 502", "HTTP 503", "HTTP 504"))
                if value is not None or "/git/blobs/" not in route or attempt == 3 or not retryable:
                    raise
                time.sleep(2 ** attempt)

    sources = sorted(set(sources + [once]))
    record.transport.api = retry_blob_read
    try:
        freeze(base, record, sources, "Freeze fixed shared tracking transfer at both actual RP-CCR stops", remote, inherited)
    finally:
        record.transport.api = original_api

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 1200)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    owner = OUT / "OWNED_CHILD"
    extras = sorted((OUT / "drive").glob("*-TRACKER_REQUESTS.json"))
    receipt = helper.publish(base, "readout", OUT, [*sources, remote, console, owner, *extras])
    for path in extras:
        binder.bound_git(base, path, receipt)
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
