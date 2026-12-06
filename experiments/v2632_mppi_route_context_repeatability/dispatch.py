"""Bind the two measured MPPI roots for balanced native query repetitions."""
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
WAVE = "phase-v2632-mppi-route-context-repeatability"
ORIGINAL = RUNS / "v2598_vertical_equal_native_proposal"
ORIGINAL_SOURCE = EXP / ORIGINAL.name
ROUTE = RUNS / "v2580_vertical_reserved_route_dynamic_transfer"
PREVIOUS = RUNS / "v2631_static_signed_pose_goal_geometry"
DIAGNOSIS = RUNS / "v2630_mppi_native_route_root_diagnosis"
PHASES = ("east", "west")
DURATIONS = (1600, 3400)
STOP = 2200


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
                           "phase-v2631-static-signed-pose-goal-geometry.service"]).returncode:
            raise RuntimeError("The prior owned geometry wave did not create a terminal queue record")
        time.sleep(10)
    verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (ORIGINAL, ROUTE, DIAGNOSIS):
        verify_closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api

    original = helper.receipt("phase-v2598-vertical-equal-native-proposal-readout")
    original_result = ORIGINAL / "drive/RESULT.json"
    source_manifest = ORIGINAL / "SOURCE_READBACK.json"
    original_sources = [ORIGINAL_SOURCE / name for name in ("run.py", "dispatch.py")]
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    for path in [original_result, source_manifest, *original_sources]:
        binder.bound_git(base, path, original)
        sources.append(path)
    sources.append(original)
    prior = helper.receipt("phase-v2630-mppi-native-route-root-diagnosis-readout")
    result = DIAGNOSIS / "drive/RESULT.json"
    binder.bound_git(base, result, prior)
    sources.extend((prior, result))
    assert not base.read(result)["phases"]["east"]["routes"]["original"]["matches_original"]
    inherited = base.read(source_manifest)["files"]
    for phase in PHASES:
        zero = base.read(original_result)["phases"][phase]["proposals"]["MPPI"]
        assert zero["status"] == "in_domain" and zero["command"] == [0., 0.]
        task = ROUTE / f"horizontal_{phase}_limit/TASK.json"
        receipt = helper.receipt(f"phase-v2580-vertical-reserved-route-dynamic-transfer-horizontal-{phase}-limit")
        binder.bound_git(base, task, receipt)
        sources.extend((receipt, task))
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
        freeze(base, record, sources, "Freeze balanced MPPI native repetitions from both exact phase roots", remote, inherited)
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
