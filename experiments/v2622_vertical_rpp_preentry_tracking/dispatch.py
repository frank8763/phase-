"""Bind the audited pre-entry stop and compare two explicit follower designs."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2622-vertical-rpp-preentry-tracking"
PARENT = RUNS / "v2613_vertical_rpp_signed_brake_physical"
FIRST = RUNS / "v2615_vertical_rpp_reentry_native_pair"
BLOCKED = RUNS / "v2621_vertical_rpp_short_entry_geometry"
GEOMETRY = RUNS / "v2614_vertical_measured_reentry_route"
CAP = 9000
ROOT_NATIVE, STOP = 18915, 2200
SPEEDS = (.045, .06, .08)
RESPONSE_LENGTHS = (.18, .24, .32)


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PARENT, FIRST, GEOMETRY, BLOCKED):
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

    original = helper.receipt("phase-v2613-vertical-rpp-signed-brake-physical-physical")
    first = helper.receipt("phase-v2615-vertical-rpp-reentry-native-pair-readout")
    geometry = helper.receipt("phase-v2614-vertical-measured-reentry-route-readout")
    blocked = helper.receipt("phase-v2621-vertical-rpp-short-entry-geometry-readout")
    manifest = FIRST / "SOURCE_READBACK.json"
    drive = PARENT / "drive"
    reports = [drive / (name + ".json") for name in (
        "RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    for receipt, paths in ((original, reports), (first, [manifest, FIRST / "drive/RESULT.json"]),
                           (geometry, [GEOMETRY / "drive/RESULT.json"]), (blocked, [BLOCKED / "drive/RESULT.json"])):
        sources.extend((receipt, *paths))
        for path in paths:
            binder.bound_git(base, path, receipt)
    assert all(base.read(path)["passed"] for path in reports)
    assert base.read(reports[0])["physical_steps"] == ROOT_NATIVE
    assert base.read(BLOCKED / "drive/RESULT.json")["chosen_forward_route"] is None
    inherited = base.read(manifest)["files"]
    indexed = indexer.indexed_members(base, original, token)
    for filename in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz",
                     "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz"):
        relative = str((drive / "vehicle" / filename).relative_to(ROOT))
        assert inherited[relative] == indexed[relative]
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
        freeze(base, record, sources, "Freeze rear-axle route tracking comparison before the RPP commitment", remote, inherited)
    finally:
        record.transport.api = original_api

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 1800)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    owner = OUT / "OWNED_CHILD"
    schedule = OUT / "drive/SELECTED_REQUESTS.json"
    extras = [schedule] if schedule.is_file() else []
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
