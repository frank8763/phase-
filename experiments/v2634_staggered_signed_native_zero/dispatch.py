"""Bind the original map, qualified signed geometry and the native-zero worker."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2634-staggered-signed-native-zero"
GEOMETRY = RUNS / "v2633_static_signed_pose_goal_geometry"
OLD_MAP = RUNS / "v2517_heldout_layout_extension"
OLD_WORKER = EXP / "v2518_heldout_layout_native_admission/run.py"
OLD_PROOF = RUNS / "v2518_heldout_layout_native_admission/SOURCE_READBACK.json"
TASK_ID = "staggered_partition"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (GEOMETRY, OLD_MAP):
        verify_closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    geom = GEOMETRY / "drive/RESULT.json"
    old_maps = OLD_MAP / "drive/RESULT.json"
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    for tag, files in (
        ("phase-v2633-static-signed-pose-goal-geometry-readout", [geom]),
        ("phase-v2517-heldout-layout-extension-readout", [old_maps]),
        ("phase-v2518-heldout-layout-native-admission-vertical-offset-corridor-native-zero", [OLD_WORKER, OLD_PROOF]),
    ):
        receipt = helper.receipt(tag)
        for path in files:
            binder.bound_git(base, path, receipt)
        sources.extend((receipt, *files))
    row, = [entry for entry in base.read(old_maps)["cases"] if entry["task"]["task_id"] == TASK_ID]
    candidate = base.read(geom)["cases"][TASK_ID]
    assert candidate["status"] == "PLANNED_SIGNED_FULL_POSE" and candidate["clearance_m"] >= .26
    assert candidate["terminal_distance_m"] <= .32 and candidate["terminal_heading_rad"] <= .10
    task = {**row["task"], "signed_path": candidate["path"]}
    scope = OUT / TASK_ID
    scope.mkdir()
    for name, value in (("TASK.json", task), ("PUBLIC_MAP.json", row["public_map"])):
        path = scope / name
        record.save(path, record.transport.encoded(value))
        sources.append(path)
    inherited = base.read(OLD_PROOF)["files"]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name

    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    frozen = OUT / "SOURCE_READBACK.json"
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

    record.transport.api = retry_blob_read
    try:
        freeze(base, record, sorted(set([*sources, once])), "Freeze staggered model and independent native-zero audit", frozen, inherited)
    finally:
        record.transport.api = original_api
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, TASK_ID.replace("_", "-"), "measure", 180)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    product = scope / "REFERENCE"
    drive = product / "drive"
    layout = drive / "vehicle/HELDOUT_LAYOUT_BINDING.json"
    files = [*sources, once, frozen, console, OUT / "OWNED_CHILD"]
    if layout.is_file():
        files.append(layout)
    receipt = helper.publish(base, "readout", product, files)
    result = drive / "RESULT.json"
    binder.bound_git(base, result, receipt)
    assert base.read(result)["passed"] and base.read(result)["new_physical_steps"] == 0


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
