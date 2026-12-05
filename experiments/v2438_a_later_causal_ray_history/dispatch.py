"""Publish the later A evidence and the correction to the prior status."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2438_a_later_causal_ray_history"
PARENT = RUNS / "v2426_a_late_paired_observation"
PREVIOUS = RUNS / "v2437_a_causal_full_ray_history"
WAVE = "phase-v2438-a-later-causal-ray-history"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def correction(base, binding, receipt):
    body = PREVIOUS / "drive/RESULT.json"
    log = PREVIOUS / "compute.console"
    for path in (body, log):
        binding.bound_git(base, path, receipt)
    try:
        base.read(body)
    except json.JSONDecodeError:
        assert "TypeError: Object of type int64 is not JSON serializable" in log.read_text()
        assert "status=1/FAILURE" in log.read_text()
    else:
        raise RuntimeError("The previous result unexpectedly parses as complete JSON")
    path = OUT / "V2437_STATUS_CORRECTION.json"
    base.record.save(path, base.record.transport.encoded({
        "child_exit": 1, "dispatcher_exit": int((PREVIOUS / "QUEUE_EXIT").read_text()),
        "classification": "technical_failure_no_usable_full_history_result",
        "artifact_sha256": binding.digest(base.record, body),
        "failure_release_id": base.read(receipt)["release_id"], "new_physical_steps": 0,
    }))
    return [path, body, log, receipt]


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    close = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py")
    close.verify_closed(PREVIOUS)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    bind = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    shared = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    shared.OUT, shared.HERE, shared.WAVE = OUT, HERE, WAVE
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Phase A two later causal-ray roots and the preserved prior serialization failure."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    manifest = PREVIOUS / "SOURCE_READBACK.json"
    receipt = helper.receipt("phase-v2437-a-causal-full-ray-history-readout")
    bind.bound_git(base, manifest, receipt)
    inherited = dict(base.read(manifest)["files"])
    assert all(bind.digest(record, ROOT / name) == sha for name, sha in inherited.items())
    files = [HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")]
    files += [manifest, *correction(base, bind, receipt)]
    proof = OUT / "SOURCE_READBACK.json"
    once = OUT / "QUEUE.once"
    with base.locks():
        with once.open("x") as stream:
            stream.write(datetime.now(timezone.utc).isoformat()+"\n")
        record.sync(files, "Freeze unused later A causal-ray roots and retain earlier write failure")
        checked = record.readback(files)
        for path, sha in checked["files"].items():
            assert inherited.setdefault(path, sha) == sha
        record.save(proof, record.transport.encoded({"commit": checked["commit"], "files": inherited}))
    console = shared.compute(base)
    result = OUT / "drive/RESULT.json"
    passed = False
    try:
        rows = base.read(result)["cases"]
        passed = [(row["native_tick"], row["arm"]) for row in rows] == [
            (4000, "stationary"), (4000, "active"), (4250, "stationary"), (4250, "active")]
    except (OSError, KeyError, json.JSONDecodeError):
        pass
    terminal = OUT / "COMPUTE_EXIT"
    terminal.write_text("0\n" if passed else "1\n")
    helper.publish(base, "readout", OUT, [*files, once, proof, console, terminal, OUT / "OWNED_CHILD"])
    assert passed


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
