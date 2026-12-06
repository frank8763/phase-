"""Freeze the archived signed rejection for a controlled budget contrast."""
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
PRIOR = RUNS / "v2674_prospective_braked_reference_screen"
COMPARISON = RUNS / "v2678_prospective_static_four_methods"
KEY = "east_offset_approach_bar"
WAVE = "phase-v2679-signed-reference-motion-budget"
PRECEDING = "phase-v2674-prospective-braked-reference-screen"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (COMPARISON / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2678-prospective-static-four-methods"]).returncode:
            raise RuntimeError("The paired static queue has no active owner or terminal state")
        time.sleep(5)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    closed(COMPARISON)
    closed(PRIOR)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    scope = PRIOR / KEY
    prediction = helper.receipt(PRECEDING + "-east-offset-approach-bar-prediction")
    zero = helper.receipt(PRECEDING + "-east-offset-approach-bar-native-zero")
    paired_receipt = helper.receipt("phase-v2678-prospective-static-four-methods-summary")
    paired_result = COMPARISON / "SUMMARY/drive/RESULT.json"
    binder.bound_git(base, paired_result, paired_receipt)
    source = PRIOR / "SOURCE_READBACK.json"
    outcome = scope / "PREDICTION/drive/RESULT.json"
    zero_inputs = scope / "ZERO_INPUTS.json"
    sources = [source, outcome, zero_inputs, prediction, zero, paired_result, paired_receipt,
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    for path in (source, outcome, zero_inputs):
        binder.bound_git(base, path, prediction)
    assert base.read(outcome)["selected"] is None
    inherited = base.read(source)["files"]
    index = indexer.indexed_members(base, zero, token)
    for path, sha in base.read(zero_inputs)["files"].items():
        assert index[path] == sha
        assert inherited.setdefault(path, sha) == sha, path
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sources, "Freeze the controlled signed-reference motion budget comparison", remote, inherited)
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
    candidate = OUT / "drive/SIGNED_REQUESTS.json"
    extra = [candidate] if candidate.is_file() else []
    receipt = helper.publish(base, "readout", OUT, [*sources, remote, console, OUT / "OWNED_CHILD", *extra])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, receipt)
    assert base.read(result)["completed"]
    for path in extra:
        binder.bound_git(base, path, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
