"""Bind both audited re-entry stops for an independent native continuation screen."""
from datetime import datetime, timezone
import importlib.util
import os
import subprocess
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2617-vertical-rpp-reentry-stopped-pair"
PARENT = RUNS / "v2616_vertical_rpp_reentry_physical_pair"
PARENT_UNIT = "phase-v2616-vertical-rpp-reentry-physical-pair.service"
FIRST = RUNS / "v2615_vertical_rpp_reentry_native_pair"
GEOMETRY = RUNS / "v2614_vertical_measured_reentry_route"
COMMON = RUNS / "v2580_vertical_reserved_route_dynamic_transfer/horizontal_west_limit"
DURATIONS = (5, 100, 200, 400, 800, 1200, 1600, 2200, 3400)
ROOT_NATIVE, STOP = 21515, 2200
LABELS = ("original", "rebuilt")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    while not (PARENT / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet", PARENT_UNIT]).returncode:
            raise RuntimeError("The owned V2616 queue ended without its terminal record")
        time.sleep(10)
    for scope in (PARENT, FIRST, GEOMETRY):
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

    parent_summary = helper.receipt("phase-v2616-vertical-rpp-reentry-physical-pair-summary")
    state = PARENT / "SUMMARY/drive/RESULT.json"
    binder.bound_git(base, state, parent_summary)
    assert all(base.read(state)["arms"][label]["classification"] == "other_nonarrival" for label in LABELS)
    first = helper.receipt("phase-v2615-vertical-rpp-reentry-native-pair-readout")
    geometry = helper.receipt("phase-v2614-vertical-measured-reentry-route-readout")
    common_route = helper.receipt("phase-v2580-vertical-reserved-route-dynamic-transfer-horizontal-west-limit")
    first_result = FIRST / "drive/RESULT.json"
    rebuilt = GEOMETRY / "drive/RESULT.json"
    manifest = PARENT / "SOURCE_READBACK.json"
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    sources.extend((parent_summary, state))
    for receipt, paths in ((first, [first_result]), (geometry, [rebuilt]), (common_route, [COMMON / "TASK.json"])):
        sources.extend((receipt, *paths))
        for path in paths:
            binder.bound_git(base, path, receipt)

    inherited = base.read(manifest)["files"]
    for label in LABELS:
        receipt = helper.receipt(f"phase-v2616-vertical-rpp-reentry-physical-pair-{label}-physical")
        drive = PARENT / label / "drive"
        reports = [drive / (name + ".json") for name in (
            "RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
        for path in (manifest, *reports):
            binder.bound_git(base, path, receipt)
        assert all(base.read(path)["passed"] for path in reports)
        result = base.read(reports[0])
        assert result["physical_steps"] == ROOT_NATIVE and result["stop_native"] == STOP
        sources.extend((receipt, *reports, manifest))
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
        freeze(base, record, sources, "Freeze native continuation at both audited route stops", remote, inherited)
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
    owner = OUT / "OWNED_CHILD"
    receipt = helper.publish(base, "readout", OUT, [*sources, remote, console, owner])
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
