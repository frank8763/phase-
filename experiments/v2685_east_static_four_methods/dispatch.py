"""Run the four signed arms serially after the archived input barrier."""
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
QUALIFICATION = RUNS / "v2674_prospective_braked_reference_screen"
ENTRY = RUNS / "v2683_east_signed_native_entry"
DIAGNOSIS = RUNS / "v2684_east_rpccr_binding_diagnosis"
GRID = ENTRY / "grid"
KEY = "east_offset_approach_bar"
METHODS = ("RP-CCR", "RPP", "DWA", "MPPI")
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")
WAVE = "phase-v2685-east-static-four-methods"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    deadline = time.monotonic() + 14400
    os.chdir(ROOT)
    while not (DIAGNOSIS / "QUEUE_EXIT").is_file():
        active = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2684-east-rpccr-binding-diagnosis"])
        if active.returncode and not (DIAGNOSIS / "QUEUE_EXIT").is_file():
            raise RuntimeError("The binding diagnosis has no owned terminal state")
        time.sleep(2)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    closed(ENTRY)
    closed(DIAGNOSIS)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    inlet = helper.receipt("phase-v2683-east-signed-native-entry-readout")
    diagnosis = helper.receipt("phase-v2684-east-rpccr-binding-diagnosis-readout")
    source = ENTRY / "SOURCE_READBACK.json"
    input_grid = GRID / "drive/PUBLIC_STATIC_GRID.json"
    previous = DIAGNOSIS / "drive/RESULT.json"
    for path in (source, input_grid, ENTRY / "drive/RESULT.json"):
        binder.bound_git(base, path, inlet)
    binder.bound_git(base, previous, diagnosis)
    assert base.read(previous)["completed"] and base.read(previous)["prior_technical_censors_preserved"] == 2
    inherited = base.read(source)["files"]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = [once, inlet, source, input_grid, previous, diagnosis,
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py", "static_policy.py"))]
    freeze(base, record, sources, "Freeze the second independent static map for four signed methods from reset", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    statuses = {method: {"classification": "unexecuted"} for method in METHODS}
    receipts = []
    for method in METHODS:
        if time.monotonic() + 2700 > deadline:
            break
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        label = method.lower()
        try:
            console = helper.invoke(base, label, "capture", 2400)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / label
        drive = scope / "drive"
        extras = [drive / name for name in ("SIGNED_BLOCKS.jsonl", "NATIVE_REPLIES.jsonl", "CAUSAL_AUDIT.json",
                                           "SOURCE_MANIFEST.json") if (drive / name).is_file()]
        receipt = helper.publish(base, f"{label}-physical", scope, [*sources, remote, console, OUT / "OWNED_CHILD", *extras])
        receipts.append(receipt)
        result = drive / "RESULT.json"
        if not result.is_file():
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            statuses[method] = {"classification": "technical_censor", "failure": base.read(failure)}
            break
        for path in (result, *(drive / f"{name}.json" for name in AUDITS)):
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
        statuses[method] = {**base.read(result), "release_id": base.read(receipt)["release_id"]}
        if statuses[method]["classification"] == "technical_censor":
            break
    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"layout": KEY, "independent_static_validation_slots": len(METHODS), "arms": statuses}))
    receipt = helper.publish(base, "summary", summary.parent.parent, [once, remote, *receipts])
    binder.bound_git(base, summary, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
