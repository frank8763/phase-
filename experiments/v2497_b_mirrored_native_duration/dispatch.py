"""Schedule one frozen same-command comparison from the verified B anchor."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2497-b-mirrored-native-duration"
CASE = "visible_crossing_B"
SITE = "minus30"
ARMS = ("fixed",)
ROOTS = {}
PARENT = RUNS / "v2407_joint_crossing_pairs"
REFERENCE = RUNS / "v2406_joint_crossing_references"
REGISTERED = PARENT / SITE
DENSE = REGISTERED / CASE / "DENSE/drive"
PREFIX_CODE = EXP / "v2476_b_native_preflight_binding/run.py"
ENTRY = RUNS / "v2476_b_native_preflight_binding"
ENTRY_TAG = "phase-v2476-b-native-preflight-binding-readout"
REPORT = RUNS / "v2496_b_commitment_figure_layout"
REPORT_WAVE = "phase-v2496-b-commitment-figure-layout"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    terminal = REPORT / "QUEUE_EXIT"
    deadline = time.monotonic() + 3960
    while not terminal.is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", REPORT_WAVE]).returncode == 0
        time.sleep(8)
    assert terminal.read_text().strip() == "0"
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = helper.load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    api = base.transport_api
    record = base.record

    def describe(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Same-command certification contrast and common duration bank for all saved native proposals."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, *(HERE / name for name in ("dispatch.py", "run.py", "PROTOCOL.md"))]

    def bind(path, tag):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path)

    assert bind(REPORT / "drive/RESULT.json", REPORT_WAVE + "-readout")["passed"]
    assert bind(ENTRY / "drive/RESULT.json", ENTRY_TAG)["causal_root_native"] == 3045
    inherited = bind(ENTRY / "SOURCE_READBACK.json", ENTRY_TAG)["files"]
    assert inherited[str(PREFIX_CODE.relative_to(ROOT))] == binder.digest(record, PREFIX_CODE)
    assert all(binder.digest(record, ROOT / name) == sha for name, sha in inherited.items())

    proof = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze the other B crossing's common commitment-duration checks", proof, inherited)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, "fixed", "preflight", 300)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    owner = OUT / "OWNED_CHILD"
    scores = OUT / "drive/MATCHED_PREFIX_SCORES.jsonl"
    durations = OUT / "drive/NATIVE_DURATION_SCORES.jsonl"
    receipt = helper.publish(base, "readout", OUT, [*source, proof, console,
                             *(p for p in (owner, scores, durations) if p.is_file())])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, receipt)
    assert base.read(result)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
