"""Bind the original native zero and fully modeled signed reference."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2637-staggered-signed-reference-physical"
NATIVE = RUNS / "v2634_staggered_signed_native_zero"
SCOPE = NATIVE / "staggered_partition/REFERENCE/drive"
GEOMETRY = RUNS / "v2633_static_signed_pose_goal_geometry"
TRACKER = RUNS / "v2622_vertical_rpp_preentry_tracking"
SCREEN = RUNS / "v2636_staggered_signed_tracking_reserve"
BLOCK = 400
METHOD = "STAGGERED-SIGNED-REFERENCE"
CAP, STOP = 24000, 2200


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (NATIVE, TRACKER, GEOMETRY, SCREEN):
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
    geometry = helper.receipt("phase-v2633-static-signed-pose-goal-geometry-readout")
    native = helper.receipt("phase-v2634-staggered-signed-native-zero-readout")
    source_manifest = TRACKER / "SOURCE_READBACK.json"
    geometry_result = GEOMETRY / "drive/RESULT.json"
    native_result = SCOPE / "RESULT.json"
    native_manifest = NATIVE / "SOURCE_READBACK.json"
    native_layout = SCOPE / "vehicle/HELDOUT_LAYOUT_BINDING.json"
    task = NATIVE / "staggered_partition/TASK.json"
    known = NATIVE / "staggered_partition/PUBLIC_MAP.json"
    selection = SCREEN / "drive/RESULT.json"
    requests = SCREEN / "drive/SIGNED_REQUESTS.json"
    vetted = helper.receipt("phase-v2636-staggered-signed-tracking-reserve-readout")
    for file in (selection, requests):
        binder.bound_git(base, file, vetted)
    selected = base.read(selection)["selected"]
    assert selected["modeled_signed_plan_admitted"]
    assert [(row["gear"], row["motion_native"], row["stop_native"]) for row in selected["segments"]] == [
        (1, 1210, STOP), (-1, 1135, STOP), (1, 9850, STOP)]
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    sources.extend((selection, requests, vetted, EXP / "v2513_heldout_map_native_admission/scene.py"))
    for receipt, paths in ((tracker_receipt, [source_manifest, TRACKER / "drive/RESULT.json"]),
                           (geometry, [geometry_result]), (native, [native_result, native_manifest, native_layout, task, known])):
        sources.extend((receipt, *paths))
        for path in paths:
            binder.bound_git(base, path, receipt)
    assert base.read(native_result)["passed"] and base.read(native_result)["new_physical_steps"] == 0
    assert base.read(geometry_result)["cases"]["staggered_partition"]["status"] == "PLANNED_SIGNED_FULL_POSE"
    inherited = base.read(source_manifest)["files"]
    for name, sha in base.read(native_manifest)["files"].items():
        assert inherited.setdefault(name, sha) == sha, name
    assert base.read(native_result)["public_map_sha256"] == binder.digest(record, known)
    assert base.read(native_layout)["model_sha256"] == base.read(native_result)["model_sha256"]
    selected_archive = indexer.indexed_members(base, vetted, token)
    for path in (selection, requests):
        assert selected_archive[str(path.relative_to(ROOT))] == binder.digest(record, path)
    indexed = indexer.indexed_members(base, native, token)
    for filename in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb"):
        relative = str((SCOPE / "vehicle" / filename).relative_to(ROOT))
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
        freeze(base, record, sources, "Freeze audited staggered map signed motion, complete gear brakes, and reference capture", remote, inherited)
    finally:
        record.transport.api = original_api

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "staggered", "capture", 2400)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    owner = OUT / "OWNED_CHILD"
    extras = [OUT / "drive" / name for name in ("SIGNED_BLOCKS.jsonl", "RECONSTRUCTED_SIGNED_BLOCKS.jsonl",
                                               "CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json", "SOURCE_MANIFEST.json")
              if (OUT / "drive" / name).is_file()]
    receipt = helper.publish(base, "readout", OUT, [*sources, remote, console, owner, *extras])
    for path in extras:
        binder.bound_git(base, path, receipt)
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, receipt)
    for name in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT"):
        proof = OUT / "drive" / (name + ".json")
        binder.bound_git(base, proof, receipt)
        assert base.read(proof)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
