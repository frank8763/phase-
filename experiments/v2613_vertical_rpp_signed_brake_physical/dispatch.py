"""Authorize one measured-root retreat after independent screen readback."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2613-vertical-rpp-signed-brake-physical"
PARENT = RUNS / "v2606_vertical_continuation_readback_recovery"
ROOT_DRIVE = PARENT / "west-rpp/drive"
SCREEN = RUNS / "v2612_vertical_signed_reentry_screen"
GEOMETRY = RUNS / "v2611_vertical_rpp_geometric_reentry"
PRIOR_END, MOTION, STOP = 15515, 1200, 2200
COMMAND = (-.04, -.02)
METHOD = "WEST-RPP-SIGNED-RETREAT"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PARENT, SCREEN, GEOMETRY):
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

    original = helper.receipt("phase-v2606-vertical-continuation-readback-recovery-west-rpp-physical")
    screening = helper.receipt("phase-v2612-vertical-signed-reentry-screen-readout")
    geometry = helper.receipt("phase-v2611-vertical-rpp-geometric-reentry-readout")
    reports = [ROOT_DRIVE / (name + ".json") for name in (
        "RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
    assert all(base.read(path)["passed"] for path in reports)
    assert base.read(reports[0])["physical_steps"] == 15515
    manifest = SCREEN / "SOURCE_READBACK.json"
    baseline = SCREEN / "drive/RESULT.json"
    signed = GEOMETRY / "drive/RESULT.json"
    assert base.read(signed)["chosen_signed_route"]
    selected = base.read(baseline)["selected"]
    assert selected["join_qualified"] and selected["actor_coverage_gap_m"] == 0.
    assert selected["motion_native"] == MOTION and selected["stop_native"] == STOP
    assert (selected["reverse_speed_m_s"], selected["reverse_speed_m_s"] * selected["curvature_per_m"]) == COMMAND
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    entry = RUNS / "v2549_vertical_full_stop_reference/horizontal_west_limit"
    entry_receipt = helper.receipt("phase-v2549-vertical-full-stop-reference-horizontal-west-limit-full-stop")
    entry_files = [entry / name for name in ("TASK.json", "PUBLIC_MAP.json")]
    for path in entry_files:
        binder.bound_git(base, path, entry_receipt)
    sources.extend([entry_receipt, *entry_files])
    sources.extend(EXP / name for name in (
        "v1044_curvature_speed_prediction/model.py",
        "v1003_causal_recovery_execution/predictor.py",
        "v993_steering_transient_diagnosis/vehicle_control.py",
    ))
    for receipt, paths in ((original, reports), (screening, [manifest, baseline]), (geometry, [signed])):
        sources.extend((receipt, *paths))
        for path in paths:
            binder.bound_git(base, path, receipt)

    indexed = indexer.indexed_members(base, original, token)
    inherited = base.read(manifest)["files"]
    for filename in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz",
                     "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz"):
        relative = str((ROOT_DRIVE / "vehicle" / filename).relative_to(ROOT))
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
        freeze(base, record, sources, "Freeze one measured-root west RPP reverse and brake", remote, inherited)
    finally:
        record.transport.api = original_api

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "west-rpp", "capture", 1800)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    owner = OUT / "OWNED_CHILD"
    drive = OUT / "drive"
    extras = [drive / name for name in ("REVERSE_DECISION.json", "SOURCE_MANIFEST.json", "CAUSAL_AUDIT.json")
              if (drive / name).is_file()]
    receipt = helper.publish(base, "physical", OUT, [*sources, remote, console, owner, *extras])
    result = drive / "RESULT.json"
    if result.is_file():
        for path in (result, *(drive / (name + ".json") for name in (
                "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT"))):
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
    else:
        binder.bound_git(base, drive / "FAILURE.json", receipt)
        raise RuntimeError("The single physical retreat was archived with no eligible outcome")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
